"""SQLAlchemy models mirroring the DBML schema."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import relationship

from app.database import Base

UUID_COL = String(36)


def gen_uuid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(UUID_COL, primary_key=True, default=gen_uuid)
    email = Column(String(255), unique=True, nullable=False)
    name = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)

    problems = relationship("Problem", back_populates="user")


class Problem(Base):
    __tablename__ = "problems"

    id = Column(UUID_COL, primary_key=True, default=gen_uuid)
    user_id = Column(UUID_COL, ForeignKey("users.id"), nullable=True)
    name = Column(String(255))
    status = Column(String(50), default="pending")
    num_vehicles = Column(Integer, nullable=False)
    vehicle_capacity = Column(Numeric(12, 4), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    solved_at = Column(DateTime)

    user = relationship("User", back_populates="problems")
    locations = relationship("Location", back_populates="problem", cascade="all, delete-orphan")
    distance_matrix = relationship(
        "DistanceMatrix",
        back_populates="problem",
        cascade="all, delete-orphan",
        foreign_keys="DistanceMatrix.problem_id",
    )
    solutions = relationship("Solution", back_populates="problem", cascade="all, delete-orphan")
    solver_logs = relationship("SolverLog", back_populates="problem", cascade="all, delete-orphan")


class Location(Base):
    __tablename__ = "locations"

    id = Column(UUID_COL, primary_key=True, default=gen_uuid)
    problem_id = Column(UUID_COL, ForeignKey("problems.id"), nullable=False)
    external_id = Column(String(100))
    label = Column(String(255))
    address = Column(Text)
    latitude = Column(Numeric(12, 8))
    longitude = Column(Numeric(12, 8))
    demand = Column(Numeric(12, 4), nullable=False)
    is_depot = Column(Boolean, default=False)

    problem = relationship("Problem", back_populates="locations")
    distance_from = relationship(
        "DistanceMatrix",
        foreign_keys="DistanceMatrix.from_location_id",
        back_populates="from_location",
    )
    distance_to = relationship(
        "DistanceMatrix",
        foreign_keys="DistanceMatrix.to_location_id",
        back_populates="to_location",
    )
    route_stops = relationship("RouteStop", back_populates="location")


class DistanceMatrix(Base):
    __tablename__ = "distance_matrix"

    id = Column(UUID_COL, primary_key=True, default=gen_uuid)
    problem_id = Column(UUID_COL, ForeignKey("problems.id"), nullable=False)
    from_location_id = Column(UUID_COL, ForeignKey("locations.id"), nullable=False)
    to_location_id = Column(UUID_COL, ForeignKey("locations.id"), nullable=False)
    travel_time_seconds = Column(Integer, nullable=False)
    distance_meters = Column(Integer, nullable=False)
    fetched_at = Column(DateTime, default=datetime.utcnow)

    problem = relationship("Problem", back_populates="distance_matrix")
    from_location = relationship("Location", foreign_keys=[from_location_id], back_populates="distance_from")
    to_location = relationship("Location", foreign_keys=[to_location_id], back_populates="distance_to")


class Solution(Base):
    __tablename__ = "solutions"

    id = Column(UUID_COL, primary_key=True, default=gen_uuid)
    problem_id = Column(UUID_COL, ForeignKey("problems.id"), nullable=False)
    total_distance = Column(Numeric(14, 4))
    dual_bound = Column(Numeric(14, 4))
    optimality_gap = Column(Numeric(8, 6))
    iterations = Column(Integer)
    solver_status = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)

    problem = relationship("Problem", back_populates="solutions")
    routes = relationship("Route", back_populates="solution", cascade="all, delete-orphan")


class Route(Base):
    __tablename__ = "routes"

    id = Column(UUID_COL, primary_key=True, default=gen_uuid)
    solution_id = Column(UUID_COL, ForeignKey("solutions.id"), nullable=False)
    vehicle_index = Column(Integer, nullable=False)
    total_demand = Column(Numeric(12, 4))
    total_distance = Column(Numeric(14, 4))
    stop_count = Column(Integer)

    solution = relationship("Solution", back_populates="routes")
    route_stops = relationship("RouteStop", back_populates="route", cascade="all, delete-orphan", order_by="RouteStop.stop_sequence")


class RouteStop(Base):
    __tablename__ = "route_stops"

    id = Column(UUID_COL, primary_key=True, default=gen_uuid)
    route_id = Column(UUID_COL, ForeignKey("routes.id"), nullable=False)
    location_id = Column(UUID_COL, ForeignKey("locations.id"), nullable=False)
    stop_sequence = Column(Integer, nullable=False)
    arrival_time_seconds = Column(Integer)

    route = relationship("Route", back_populates="route_stops")
    location = relationship("Location", back_populates="route_stops")


class SolverLog(Base):
    __tablename__ = "solver_log"

    id = Column(UUID_COL, primary_key=True, default=gen_uuid)
    problem_id = Column(UUID_COL, ForeignKey("problems.id"), nullable=False)
    iteration = Column(Integer, nullable=False)
    lp_bound = Column(Numeric(14, 4))
    diagram_nodes = Column(Integer)
    diagram_arcs = Column(Integer)
    conflicts_found = Column(Integer)
    timestamp = Column(DateTime, default=datetime.utcnow)

    problem = relationship("Problem", back_populates="solver_logs")
