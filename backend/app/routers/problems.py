"""Problem CRUD and run endpoints."""

from decimal import Decimal
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.csv_parser import parse_locations_csv, validate_locations, ValidationError
from app.database import get_db
from app.models import Location, Problem
from app.schemas import (
    FleetConfig,
    LocationOut,
    ProblemCreateResponse,
    ProblemStatus,
    RouteOut,
    RouteStopOut,
    SolutionOut,
)
from app.tasks import run_problem_pipeline, _run_pipeline_async

router = APIRouter()


def _problem_to_status(p: Problem) -> ProblemStatus:
    return ProblemStatus(
        id=p.id,
        name=p.name,
        status=p.status,
        num_vehicles=p.num_vehicles,
        vehicle_capacity=p.vehicle_capacity,
        created_at=p.created_at,
        solved_at=p.solved_at,
    )


@router.post("", response_model=ProblemCreateResponse)
async def create_problem(
    locations_file: UploadFile = File(...),
    num_vehicles: int = Form(...),
    vehicle_capacity: float = Form(...),
    problem_name: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """Create problem from locations CSV and fleet config."""
    try:
        if not locations_file.filename or not locations_file.filename.lower().endswith(".csv"):
            raise HTTPException(400, "Locations file must be a CSV")
        content = await locations_file.read()
        rows = parse_locations_csv(content)
        try:
            validated = validate_locations(rows, num_vehicles, vehicle_capacity)
        except ValidationError as e:
            raise HTTPException(400, detail={"message": e.message, "details": e.details})

        problem = Problem(
            user_id=None,
            name=(problem_name or locations_file.filename or "problem")[:255],
            status="pending",
            num_vehicles=num_vehicles,
            vehicle_capacity=Decimal(str(vehicle_capacity)),
        )
        db.add(problem)
        await db.flush()
        for row in validated:
            loc = Location(
                problem_id=problem.id,
                external_id=(row.location_id or "")[:100],
                label=(row.location_id or "")[:255],
                address=row.address[:5000] if row.address else None,
                latitude=Decimal(str(row.latitude)) if row.latitude is not None else None,
                longitude=Decimal(str(row.longitude)) if row.longitude is not None else None,
                demand=Decimal(str(row.demand)),
                is_depot=row.is_depot,
            )
            db.add(loc)
        return ProblemCreateResponse(problem_id=problem.id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            500,
            detail={"message": "Server error during upload.", "details": [str(e)]},
        )


@router.get("/{problem_id}", response_model=ProblemStatus)
async def get_problem(problem_id: str, db: AsyncSession = Depends(get_db)):
    """Get problem status and metadata."""
    result = await db.execute(select(Problem).where(Problem.id == problem_id))
    problem = result.scalar_one_or_none()
    if not problem:
        raise HTTPException(404, "Problem not found")
    return _problem_to_status(problem)


@router.get("")
async def list_problems(
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    """List all problems (no auth filter for now)."""
    result = await db.execute(select(Problem).order_by(Problem.created_at.desc()).offset(skip).limit(limit))
    problems_list = result.scalars().all()
    return [_problem_to_status(p) for p in problems_list]


@router.delete("/{problem_id}")
async def delete_problem(problem_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a problem and associated data."""
    result = await db.execute(select(Problem).where(Problem.id == problem_id))
    problem = result.scalar_one_or_none()
    if not problem:
        raise HTTPException(404, "Problem not found")
    await db.delete(problem)
    await db.commit()
    return {"ok": True}


@router.post("/{problem_id}/run")
async def run_problem(problem_id: str, db: AsyncSession = Depends(get_db)):
    """Enqueue solver pipeline (Celery), or run in-process if no Redis. Returns task_id or solution_id."""
    result = await db.execute(select(Problem).where(Problem.id == problem_id))
    problem = result.scalar_one_or_none()
    if not problem:
        raise HTTPException(404, "Problem not found")
    if problem.status == "running":
        raise HTTPException(409, "Problem is already running")
    if settings.redis_url:
        try:
            task = run_problem_pipeline.delay(problem_id)
            return {"task_id": task.id}
        except Exception:
            pass
    solution_id = await _run_pipeline_async(problem_id, "in-process")
    if solution_id:
        return {"solution_id": solution_id}
    raise HTTPException(500, detail="Solver failed.")


@router.get("/{problem_id}/solution", response_model=SolutionOut)
async def get_solution(problem_id: str, db: AsyncSession = Depends(get_db)):
    """Get the latest solution for a problem with routes and stops."""
    from app.models import Solution, Route, RouteStop, Location

    result = await db.execute(select(Problem).where(Problem.id == problem_id))
    problem = result.scalar_one_or_none()
    if not problem:
        raise HTTPException(404, "Problem not found")
    result = await db.execute(
        select(Solution).where(Solution.problem_id == problem_id).order_by(Solution.created_at.desc()).limit(1)
    )
    solution = result.scalar_one_or_none()
    if not solution:
        raise HTTPException(404, "No solution yet")
    result = await db.execute(select(Route).where(Route.solution_id == solution.id).order_by(Route.vehicle_index))
    routes = result.scalars().all()
    route_outs = []
    for route in routes:
        result = await db.execute(
            select(RouteStop, Location)
            .join(Location, RouteStop.location_id == Location.id)
            .where(RouteStop.route_id == route.id)
            .order_by(RouteStop.stop_sequence)
        )
        stops = []
        for rs, loc in result.all():
            stops.append(RouteStopOut(
                location_id=loc.id,
                label=loc.label,
                address=loc.address,
                latitude=loc.latitude,
                longitude=loc.longitude,
                demand=loc.demand,
                stop_sequence=rs.stop_sequence,
                arrival_time_seconds=rs.arrival_time_seconds,
            ))
        route_outs.append(RouteOut(
            id=route.id,
            vehicle_index=route.vehicle_index,
            total_demand=route.total_demand,
            total_distance=route.total_distance,
            stop_count=route.stop_count,
            stops=stops,
        ))
    return SolutionOut(
        id=solution.id,
        total_distance=solution.total_distance,
        dual_bound=solution.dual_bound,
        optimality_gap=solution.optimality_gap,
        iterations=solution.iterations,
        solver_status=solution.solver_status,
        created_at=solution.created_at,
        routes=route_outs,
    )


@router.get("/{problem_id}/solver-log")
async def get_solver_log(problem_id: str, db: AsyncSession = Depends(get_db)):
    """Get solver log entries for a problem (iteration, lp_bound, diagram size, conflicts)."""
    from app.models import SolverLog

    result = await db.execute(
        select(SolverLog)
        .where(SolverLog.problem_id == problem_id)
        .order_by(SolverLog.iteration)
    )
    logs = result.scalars().all()
    return [
        {
            "iteration": log.iteration,
            "lp_bound": float(log.lp_bound) if log.lp_bound is not None else None,
            "diagram_nodes": log.diagram_nodes,
            "diagram_arcs": log.diagram_arcs,
            "conflicts_found": log.conflicts_found,
            "timestamp": log.timestamp.isoformat() if log.timestamp else None,
        }
        for log in logs
    ]
