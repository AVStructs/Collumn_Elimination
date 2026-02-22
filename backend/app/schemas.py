"""Pydantic schemas for API request/response."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class FleetConfig(BaseModel):
    """Fleet configuration for a problem."""

    num_vehicles: int = Field(..., gt=0, description="Number of vehicles K")
    vehicle_capacity: float = Field(..., gt=0, description="Max demand per vehicle Q")
    problem_name: Optional[str] = Field(None, max_length=255)


class ProblemCreateResponse(BaseModel):
    problem_id: str


class ProblemStatus(BaseModel):
    id: str
    name: Optional[str]
    status: str
    num_vehicles: int
    vehicle_capacity: Decimal
    created_at: datetime
    solved_at: Optional[datetime] = None


class LocationOut(BaseModel):
    id: str
    external_id: Optional[str]
    label: Optional[str]
    address: Optional[str]
    latitude: Optional[Decimal]
    longitude: Optional[Decimal]
    demand: Decimal
    is_depot: bool


class RouteStopOut(BaseModel):
    location_id: str
    label: Optional[str]
    address: Optional[str]
    latitude: Optional[Decimal]
    longitude: Optional[Decimal]
    demand: Decimal
    stop_sequence: int
    arrival_time_seconds: Optional[int]


class RouteOut(BaseModel):
    id: str
    vehicle_index: int
    total_demand: Decimal
    total_distance: Decimal
    stop_count: int
    stops: list[RouteStopOut] = []


class SolutionOut(BaseModel):
    id: str
    total_distance: Optional[Decimal]
    dual_bound: Optional[Decimal]
    optimality_gap: Optional[Decimal]
    iterations: Optional[int]
    solver_status: Optional[str]
    created_at: datetime
    routes: list[RouteOut] = []


class SolverLogEntry(BaseModel):
    iteration: int
    lp_bound: Optional[float]
    diagram_nodes: Optional[int]
    diagram_arcs: Optional[int]
    conflicts_found: Optional[int]
    timestamp: datetime


class TaskStatus(BaseModel):
    task_id: str
    status: str
    result: Optional[str] = None
    error: Optional[str] = None
