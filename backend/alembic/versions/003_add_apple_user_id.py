"""Add apple_user_id column for Sign in with Apple

Revision ID: 003_add_apple_user_id
Revises: 002_phase2_multi_tenant
Create Date: 2026-11-14

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add apple_user_id column - nullable for users who sign up with email/password
    op.add_column(
        "users",
        sa.Column("apple_user_id", sa.String(255), nullable=True),
    )
    # Create a unique index on apple_user_id for fast lookups
    op.create_index(
        "ix_users_apple_user_id",
        "users",
        ["apple_user_id"],
        unique=True,
        postgresql_where=sa.text("apple_user_id IS NOT NULL"),
    )
    # Make password_hash nullable for Sign in with Apple users
    op.alter_column(
        "users",
        "password_hash",
        existing_type=sa.String(255),
        nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "users",
        "password_hash",
        existing_type=sa.String(255),
        nullable=False,
    )
    op.drop_index("ix_users_apple_user_id", table_name="users")
    op.drop_column("users", "apple_user_id")
