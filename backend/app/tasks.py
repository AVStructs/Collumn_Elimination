"""
Celery tasks: run full pipeline (geocode -> matrix -> solver) and persist solution.
Progress is reported via Redis channel that WebSocket readers can subscribe to.
"""

import asyncio
import json
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import select

from app.celery_app import celery_app
from app.config import settings
from app.database import AsyncSessionLocal
from app.models import (
    DistanceMatrix,
    Location,
    Problem,
    Route,
    RouteStop,
    Solution,
    SolverLog,
)
from app.solver.column_elimination import solve_cvrp
from app.services.maps import fetch_full_matrix, geocode_address


def _run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _publish_progress(problem_id: str, payload: dict) -> None:
    try:
        from redis import Redis
        r = Redis.from_url(settings.redis_url)
        r.publish(f"progress:{problem_id}", json.dumps(payload))
        r.close()
    except Exception:
        pass


@celery_app.task(bind=True)
def run_problem_pipeline(self, problem_id: str) -> Optional[str]:
    """
    Load problem, geocode if needed, fetch matrix, run solver, save solution.
    Publishes progress to Redis channel progress:{problem_id}.
    Returns solution_id on success, None on failure.
    """
    return _run_async(_run_pipeline_async(problem_id, self.request.id))


async def _run_pipeline_async(problem_id: str, task_id: str) -> Optional[str]:
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Problem).where(Problem.id == problem_id))
        problem = result.scalar_one_or_none()
        if not problem:
            _publish_progress(problem_id, {"type": "error", "message": "Problem not found"})
            return None
        problem.status = "running"
        await session.commit()

    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Location).where(Location.problem_id == problem_id).order_by(Location.id)
            )
            locations = list(result.scalars().all())
        if not locations:
            _publish_progress(problem_id, {"type": "error", "message": "No locations"})
            return None

        depot_idx = next((i for i, loc in enumerate(locations) if loc.is_depot), 0)
        points: list[tuple[float, float]] = []
        for loc in locations:
            lat, lng = float(loc.latitude or 0), float(loc.longitude or 0)
            if (lat, lng) == (0, 0) and loc.address:
                coords = geocode_address(loc.address)
                if coords:
                    lat, lng = coords
            points.append((lat, lng))

        _publish_progress(problem_id, {"type": "step", "step": "geocoding", "status": "complete"})
        _publish_progress(problem_id, {"type": "step", "step": "matrix", "status": "running"})

        matrix_seconds = fetch_full_matrix(points)
        n = len(locations)
        if len(matrix_seconds) != n or any(len(row) != n for row in matrix_seconds):
            _publish_progress(problem_id, {"type": "error", "message": "Distance matrix failed"})
            return None

        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Problem).where(Problem.id == problem_id))
            problem = result.scalar_one_or_none()
            if not problem:
                return None
            loc_map = {loc.id: i for i, loc in enumerate(locations)}
            for i in range(n):
                for j in range(n):
                    from_id = locations[i].id
                    to_id = locations[j].id
                    dm = DistanceMatrix(
                        problem_id=problem_id,
                        from_location_id=from_id,
                        to_location_id=to_id,
                        travel_time_seconds=matrix_seconds[i][j],
                        distance_meters=matrix_seconds[i][j] * 10,
                    )
                    session.add(dm)
            await session.commit()

        _publish_progress(problem_id, {"type": "step", "step": "matrix", "status": "complete"})
        _publish_progress(problem_id, {"type": "step", "step": "solver", "status": "running"})

        demands = [float(loc.demand) for loc in locations]
        T = [list(row) for row in matrix_seconds]
        K = problem.num_vehicles
        Q = float(problem.vehicle_capacity)
        log_entries: list[dict] = []

        def progress_cb(
            iteration: int,
            lp_bound: float,
            diagram_nodes: int,
            diagram_arcs: int,
            conflicts_found: int,
        ) -> None:
            _publish_progress(problem_id, {
                "type": "iteration",
                "iteration": iteration,
                "lp_bound": lp_bound,
                "diagram_nodes": diagram_nodes,
                "diagram_arcs": diagram_arcs,
                "conflicts_found": conflicts_found,
            })
            log_entries.append({
                "iteration": iteration,
                "lp_bound": lp_bound,
                "diagram_nodes": diagram_nodes,
                "diagram_arcs": diagram_arcs,
                "conflicts_found": conflicts_found,
            })

        routes, dual_bound, iterations, solver_status = solve_cvrp(
            n=n,
            demands=demands,
            T=T,
            K=K,
            Q=Q,
            depot_idx=depot_idx,
            ng=2,
            time_limit_seconds=settings.solver_time_limit_seconds,
            max_nodes=settings.solver_max_nodes,
            optimality_gap=settings.solver_optimality_gap,
            progress_callback=progress_cb,
        )

        total_distance = sum(r["total_cost"] for r in routes) if routes else Decimal("0")
        if dual_bound and total_distance:
            gap = float((total_distance - dual_bound) / total_distance) if total_distance else 0
        else:
            gap = 0

        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Problem).where(Problem.id == problem_id))
            problem = result.scalar_one_or_none()
            if not problem:
                return None
            problem.status = "solved"
            problem.solved_at = datetime.utcnow()
            sol = Solution(
                problem_id=problem_id,
                total_distance=total_distance,
                dual_bound=Decimal(str(dual_bound)),
                optimality_gap=Decimal(str(gap)),
                iterations=iterations,
                solver_status=solver_status,
            )
            session.add(sol)
            await session.flush()
            solution_id = sol.id
            for veh_idx, r in enumerate(routes):
                route = Route(
                    solution_id=solution_id,
                    vehicle_index=veh_idx,
                    total_demand=Decimal(str(r["total_demand"])),
                    total_distance=Decimal(str(r["total_cost"])),
                    stop_count=len(r["stops"]) - 2,
                )
                session.add(route)
                await session.flush()
                arrival = 0
                for seq, loc_idx in enumerate(r["stops"]):
                    loc_id = locations[loc_idx].id
                    if seq > 0:
                        prev = r["stops"][seq - 1]
                        arrival += matrix_seconds[prev][loc_idx]
                    rs = RouteStop(
                        route_id=route.id,
                        location_id=loc_id,
                        stop_sequence=seq,
                        arrival_time_seconds=arrival if seq > 0 else None,
                    )
                    session.add(rs)
            for entry in log_entries:
                sl = SolverLog(
                    problem_id=problem_id,
                    iteration=entry["iteration"],
                    lp_bound=Decimal(str(entry["lp_bound"])),
                    diagram_nodes=entry["diagram_nodes"],
                    diagram_arcs=entry["diagram_arcs"],
                    conflicts_found=entry["conflicts_found"],
                )
                session.add(sl)
            await session.commit()

        _publish_progress(problem_id, {"type": "complete", "solution_id": solution_id})
        return solution_id
    except Exception as e:
        _publish_progress(problem_id, {"type": "error", "message": str(e)})
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Problem).where(Problem.id == problem_id))
            problem = result.scalar_one_or_none()
            if problem:
                problem.status = "failed"
                await session.commit()
        return None
