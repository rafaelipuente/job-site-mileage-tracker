"""Initial schema

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000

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
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "workdays",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "date", name="uq_user_date"),
    )
    op.create_index(op.f("ix_workdays_user_id"), "workdays", ["user_id"], unique=False)
    op.create_index(op.f("ix_workdays_date"), "workdays", ["date"], unique=False)

    stop_source = postgresql.ENUM("manual", "auto", name="stop_source", create_type=False)
    stop_source.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "stops",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workday_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("arrived_at", sa.DateTime(), nullable=False),
        sa.Column("left_at", sa.DateTime(), nullable=True),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("accuracy_m", sa.Float(), nullable=False),
        sa.Column("address", sa.String(500), nullable=False),
        sa.Column(
            "source",
            postgresql.ENUM("manual", "auto", name="stop_source", create_type=False),
            nullable=True,
            server_default="manual",
        ),
        sa.ForeignKeyConstraint(["workday_id"], ["workdays.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_stops_workday_id"), "stops", ["workday_id"], unique=False)

    leg_method = postgresql.ENUM("routing", "haversine", name="leg_method", create_type=False)
    leg_method.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "legs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workday_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("from_stop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("to_stop_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("miles", sa.Numeric(8, 2), nullable=False),
        sa.Column(
            "method",
            postgresql.ENUM("routing", "haversine", name="leg_method", create_type=False),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["workday_id"], ["workdays.id"]),
        sa.ForeignKeyConstraint(["from_stop_id"], ["stops.id"]),
        sa.ForeignKeyConstraint(["to_stop_id"], ["stops.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_legs_workday_id"), "legs", ["workday_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_legs_workday_id"), table_name="legs")
    op.drop_table("legs")
    op.execute("DROP TYPE leg_method")

    op.drop_index(op.f("ix_stops_workday_id"), table_name="stops")
    op.drop_table("stops")
    op.execute("DROP TYPE stop_source")

    op.drop_index(op.f("ix_workdays_date"), table_name="workdays")
    op.drop_index(op.f("ix_workdays_user_id"), table_name="workdays")
    op.drop_table("workdays")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
