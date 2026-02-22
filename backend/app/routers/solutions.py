"""Solution by-id endpoint."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Route, RouteStop, Solution, Location
from app.schemas import SolutionOut, RouteOut, RouteStopOut

router = APIRouter()


@router.get("/{solution_id}", response_model=SolutionOut)
async def get_solution_by_id(
    solution_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a solution by id with routes and stops."""
    result = await db.execute(select(Solution).where(Solution.id == solution_id))
    solution = result.scalar_one_or_none()
    if not solution:
        raise HTTPException(404, "Solution not found")
    result = await db.execute(
        select(Route).where(Route.solution_id == solution_id).order_by(Route.vehicle_index)
    )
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
