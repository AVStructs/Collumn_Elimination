"""Initial schema: users, problems, locations, distance_matrix, solutions, routes, route_stops, solver_log.

Revision ID: 001
Revises:
Create Date: 2025-02-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("name", sa.String(255)),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()")),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "problems",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=False), sa.ForeignKey("users.id")),
        sa.Column("name", sa.String(255)),
        sa.Column("status", sa.String(50), server_default="pending"),
        sa.Column("num_vehicles", sa.Integer(), nullable=False),
        sa.Column("vehicle_capacity", sa.Numeric(12, 4), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()")),
        sa.Column("solved_at", sa.DateTime()),
    )

    op.create_table(
        "locations",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("problem_id", postgresql.UUID(as_uuid=False), sa.ForeignKey("problems.id"), nullable=False),
        sa.Column("external_id", sa.String(100)),
        sa.Column("label", sa.String(255)),
        sa.Column("address", sa.Text()),
        sa.Column("latitude", sa.Numeric(12, 8)),
        sa.Column("longitude", sa.Numeric(12, 8)),
        sa.Column("demand", sa.Numeric(12, 4), nullable=False),
        sa.Column("is_depot", sa.Boolean(), server_default="false"),
    )

    op.create_table(
        "distance_matrix",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("problem_id", postgresql.UUID(as_uuid=False), sa.ForeignKey("problems.id"), nullable=False),
        sa.Column("from_location_id", postgresql.UUID(as_uuid=False), sa.ForeignKey("locations.id"), nullable=False),
        sa.Column("to_location_id", postgresql.UUID(as_uuid=False), sa.ForeignKey("locations.id"), nullable=False),
        sa.Column("travel_time_seconds", sa.Integer(), nullable=False),
        sa.Column("distance_meters", sa.Integer(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), server_default=sa.text("now()")),
    )

    op.create_table(
        "solutions",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("problem_id", postgresql.UUID(as_uuid=False), sa.ForeignKey("problems.id"), nullable=False),
        sa.Column("total_distance", sa.Numeric(14, 4)),
        sa.Column("dual_bound", sa.Numeric(14, 4)),
        sa.Column("optimality_gap", sa.Numeric(8, 6)),
        sa.Column("iterations", sa.Integer()),
        sa.Column("solver_status", sa.String(50)),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()")),
    )

    op.create_table(
        "routes",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("solution_id", postgresql.UUID(as_uuid=False), sa.ForeignKey("solutions.id"), nullable=False),
        sa.Column("vehicle_index", sa.Integer(), nullable=False),
        sa.Column("total_demand", sa.Numeric(12, 4)),
        sa.Column("total_distance", sa.Numeric(14, 4)),
        sa.Column("stop_count", sa.Integer()),
    )

    op.create_table(
        "route_stops",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("route_id", postgresql.UUID(as_uuid=False), sa.ForeignKey("routes.id"), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=False), sa.ForeignKey("locations.id"), nullable=False),
        sa.Column("stop_sequence", sa.Integer(), nullable=False),
        sa.Column("arrival_time_seconds", sa.Integer()),
    )

    op.create_table(
        "solver_log",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("problem_id", postgresql.UUID(as_uuid=False), sa.ForeignKey("problems.id"), nullable=False),
        sa.Column("iteration", sa.Integer(), nullable=False),
        sa.Column("lp_bound", sa.Numeric(14, 4)),
        sa.Column("diagram_nodes", sa.Integer()),
        sa.Column("diagram_arcs", sa.Integer()),
        sa.Column("conflicts_found", sa.Integer()),
        sa.Column("timestamp", sa.DateTime(), server_default=sa.text("now()")),
    )


def downgrade() -> None:
    op.drop_table("solver_log")
    op.drop_table("route_stops")
    op.drop_table("routes")
    op.drop_table("solutions")
    op.drop_table("distance_matrix")
    op.drop_table("locations")
    op.drop_table("problems")
    op.drop_table("users")
