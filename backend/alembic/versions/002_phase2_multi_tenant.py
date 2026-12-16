"""Phase 2: Multi-tenant support, saved locations, webhooks

Revision ID: 002
Revises: 001
Create Date: 2024-01-02 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create organizations table first (referenced by others)
    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("dwell_minutes", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("max_save_speed_mph", sa.Integer(), nullable=False, server_default="25"),
        sa.Column("apply_speed_filter_to_drove_via", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("dwell_minutes >= 5 AND dwell_minutes <= 30", name="ck_org_dwell_range"),
        sa.CheckConstraint("max_save_speed_mph >= 5 AND max_save_speed_mph <= 45", name="ck_org_speed_range"),
    )

    # Create API key kind enum
    api_key_kind = postgresql.ENUM("publishable", "secret", name="api_key_kind", create_type=False)
    api_key_kind.create(op.get_bind(), checkfirst=True)

    # Create org_api_keys table
    op.create_table(
        "org_api_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "kind",
            postgresql.ENUM("publishable", "secret", name="api_key_kind", create_type=False),
            nullable=False,
        ),
        sa.Column("prefix", sa.String(20), nullable=False),
        sa.Column("key_hash", sa.String(255), nullable=False),
        sa.Column("last4", sa.String(4), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_org_api_keys_org_id"), "org_api_keys", ["org_id"], unique=False)
    op.create_index(op.f("ix_org_api_keys_prefix"), "org_api_keys", ["prefix"], unique=False)

    # Create org_allowed_origins table
    op.create_table(
        "org_allowed_origins",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("origin", sa.String(500), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "origin", name="uq_org_origin"),
    )
    op.create_index(
        op.f("ix_org_allowed_origins_org_id"), "org_allowed_origins", ["org_id"], unique=False
    )

    # Create external_users table
    op.create_table(
        "external_users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("external_user_id", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "external_user_id", name="uq_org_external_user"),
    )
    op.create_index(
        op.f("ix_external_users_org_id"), "external_users", ["org_id"], unique=False
    )

    # Create org_webhooks table
    op.create_table(
        "org_webhooks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("url", sa.String(2000), nullable=False),
        sa.Column("secret_hash", sa.String(255), nullable=False),
        sa.Column("events", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=True, server_default="true"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_org_webhooks_org_id"), "org_webhooks", ["org_id"], unique=False)

    # Create webhook_deliveries table
    op.create_table(
        "webhook_deliveries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("webhook_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=True),
        sa.Column("response_body", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("success", sa.Boolean(), nullable=True, server_default="false"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("last_attempt_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["webhook_id"], ["org_webhooks.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_webhook_deliveries_webhook_id"), "webhook_deliveries", ["webhook_id"], unique=False
    )

    # Create user_role enum
    user_role = postgresql.ENUM("user", "org_admin", name="user_role", create_type=False)
    user_role.create(op.get_bind(), checkfirst=True)

    # Add role, org_id, dwell_minutes columns to users table
    op.add_column(
        "users",
        sa.Column(
            "role",
            postgresql.ENUM("user", "org_admin", name="user_role", create_type=False),
            nullable=False,
            server_default="user",
        ),
    )
    op.add_column(
        "users",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("dwell_minutes", sa.Integer(), nullable=False, server_default="10"),
    )
    op.add_column(
        "users",
        sa.Column("max_save_speed_mph", sa.Integer(), nullable=False, server_default="25"),
    )
    op.add_column(
        "users",
        sa.Column("apply_speed_filter_to_drove_via", sa.Boolean(), nullable=False, server_default="true"),
    )
    op.create_foreign_key("fk_users_org_id", "users", "organizations", ["org_id"], ["id"])
    op.create_index(op.f("ix_users_org_id"), "users", ["org_id"], unique=False)
    op.create_check_constraint("ck_user_dwell_range", "users", "dwell_minutes >= 5 AND dwell_minutes <= 30")
    op.create_check_constraint("ck_user_speed_range", "users", "max_save_speed_mph >= 5 AND max_save_speed_mph <= 45")

    # Add external_user_id to workdays (nullable for existing standalone workdays)
    op.add_column(
        "workdays",
        sa.Column("external_user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_workdays_external_user_id", "workdays", "external_users", ["external_user_id"], ["id"]
    )
    op.create_index(
        op.f("ix_workdays_external_user_id"), "workdays", ["external_user_id"], unique=False
    )

    # Make user_id nullable (workdays can now be for external_users)
    op.alter_column("workdays", "user_id", nullable=True)

    # Add unique constraint for external_user_id + date
    op.create_unique_constraint("uq_external_user_date", "workdays", ["external_user_id", "date"])

    # Create saved_location_source enum
    saved_location_source = postgresql.ENUM(
        "manual", "auto_dwell", "stop_start", name="saved_location_source", create_type=False
    )
    saved_location_source.create(op.get_bind(), checkfirst=True)

    # Create saved_locations table
    op.create_table(
        "saved_locations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workday_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("arrived_at", sa.DateTime(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(), nullable=False),
        sa.Column("left_at", sa.DateTime(), nullable=True),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("accuracy_m", sa.Float(), nullable=False),
        sa.Column("address", sa.String(500), nullable=False),
        sa.Column(
            "source",
            postgresql.ENUM("manual", "auto_dwell", "stop_start", name="saved_location_source", create_type=False),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["workday_id"], ["workdays.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_saved_locations_workday_id"), "saved_locations", ["workday_id"], unique=False
    )

    # Add saved_location_id to stops
    op.add_column(
        "stops",
        sa.Column("saved_location_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_stops_saved_location_id", "stops", "saved_locations", ["saved_location_id"], ["id"]
    )
    op.create_index(
        op.f("ix_stops_saved_location_id"), "stops", ["saved_location_id"], unique=False
    )

    # Add location references to legs
    op.add_column(
        "legs",
        sa.Column("from_location_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "legs",
        sa.Column("to_location_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_legs_from_location_id", "legs", "saved_locations", ["from_location_id"], ["id"]
    )
    op.create_foreign_key(
        "fk_legs_to_location_id", "legs", "saved_locations", ["to_location_id"], ["id"]
    )

    # Create speed_source enum
    speed_source = postgresql.ENUM("device", "computed", "unknown", name="speed_source", create_type=False)
    speed_source.create(op.get_bind(), checkfirst=True)

    # Create position_points table (raw GPS data for dwell detection)
    op.create_table(
        "position_points",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workday_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("client_point_id", sa.String(100), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("accuracy_m", sa.Float(), nullable=False),
        sa.Column("device_speed_mps", sa.Float(), nullable=True),
        sa.Column("speed_mps", sa.Float(), nullable=True),
        sa.Column(
            "speed_source",
            postgresql.ENUM("device", "computed", "unknown", name="speed_source", create_type=False),
            nullable=True,
        ),
        sa.Column("is_slow", sa.Boolean(), nullable=True),
        sa.Column("processed", sa.Boolean(), nullable=True, server_default="false"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["workday_id"], ["workdays.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workday_id", "client_point_id", name="uq_workday_client_point_id"),
    )
    op.create_index(
        op.f("ix_position_points_workday_id"), "position_points", ["workday_id"], unique=False
    )
    op.create_index(
        op.f("ix_position_points_recorded_at"), "position_points", ["recorded_at"], unique=False
    )

    # Create passed_addresses table (drove-via secondary detail)
    op.create_table(
        "passed_addresses",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workday_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("leg_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("address", sa.String(500), nullable=False),
        sa.Column("street", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["workday_id"], ["workdays.id"]),
        sa.ForeignKeyConstraint(["leg_id"], ["legs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_passed_addresses_workday_id"), "passed_addresses", ["workday_id"], unique=False
    )
    op.create_index(
        op.f("ix_passed_addresses_leg_id"), "passed_addresses", ["leg_id"], unique=False
    )


def downgrade() -> None:
    # Drop passed_addresses
    op.drop_index(op.f("ix_passed_addresses_leg_id"), table_name="passed_addresses")
    op.drop_index(op.f("ix_passed_addresses_workday_id"), table_name="passed_addresses")
    op.drop_table("passed_addresses")

    # Drop position_points
    op.drop_index(op.f("ix_position_points_recorded_at"), table_name="position_points")
    op.drop_index(op.f("ix_position_points_workday_id"), table_name="position_points")
    op.drop_table("position_points")
    op.execute("DROP TYPE speed_source")

    # Remove location references from legs
    op.drop_constraint("fk_legs_to_location_id", "legs", type_="foreignkey")
    op.drop_constraint("fk_legs_from_location_id", "legs", type_="foreignkey")
    op.drop_column("legs", "to_location_id")
    op.drop_column("legs", "from_location_id")

    # Remove saved_location_id from stops
    op.drop_index(op.f("ix_stops_saved_location_id"), table_name="stops")
    op.drop_constraint("fk_stops_saved_location_id", "stops", type_="foreignkey")
    op.drop_column("stops", "saved_location_id")

    # Drop saved_locations
    op.drop_index(op.f("ix_saved_locations_workday_id"), table_name="saved_locations")
    op.drop_table("saved_locations")
    op.execute("DROP TYPE saved_location_source")

    # Remove external_user_id from workdays
    op.drop_constraint("uq_external_user_date", "workdays", type_="unique")
    op.drop_index(op.f("ix_workdays_external_user_id"), table_name="workdays")
    op.drop_constraint("fk_workdays_external_user_id", "workdays", type_="foreignkey")
    op.drop_column("workdays", "external_user_id")

    # Make user_id required again
    op.alter_column("workdays", "user_id", nullable=False)

    # Remove dwell_minutes, speed settings, role and org_id from users
    op.drop_constraint("ck_user_speed_range", "users", type_="check")
    op.drop_constraint("ck_user_dwell_range", "users", type_="check")
    op.drop_column("users", "apply_speed_filter_to_drove_via")
    op.drop_column("users", "max_save_speed_mph")
    op.drop_column("users", "dwell_minutes")
    op.drop_index(op.f("ix_users_org_id"), table_name="users")
    op.drop_constraint("fk_users_org_id", "users", type_="foreignkey")
    op.drop_column("users", "org_id")
    op.drop_column("users", "role")
    op.execute("DROP TYPE user_role")

    # Drop webhook_deliveries
    op.drop_index(op.f("ix_webhook_deliveries_webhook_id"), table_name="webhook_deliveries")
    op.drop_table("webhook_deliveries")

    # Drop org_webhooks
    op.drop_index(op.f("ix_org_webhooks_org_id"), table_name="org_webhooks")
    op.drop_table("org_webhooks")

    # Drop external_users
    op.drop_index(op.f("ix_external_users_org_id"), table_name="external_users")
    op.drop_table("external_users")

    # Drop org_allowed_origins
    op.drop_index(op.f("ix_org_allowed_origins_org_id"), table_name="org_allowed_origins")
    op.drop_table("org_allowed_origins")

    # Drop org_api_keys
    op.drop_index(op.f("ix_org_api_keys_prefix"), table_name="org_api_keys")
    op.drop_index(op.f("ix_org_api_keys_org_id"), table_name="org_api_keys")
    op.drop_table("org_api_keys")
    op.execute("DROP TYPE api_key_kind")

    # Drop organizations
    op.drop_table("organizations")
