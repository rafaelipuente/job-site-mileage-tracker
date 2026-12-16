import uuid
from datetime import datetime, date
from decimal import Decimal
from enum import Enum as PyEnum

from sqlalchemy import (
    String,
    DateTime,
    Date,
    ForeignKey,
    Numeric,
    Enum,
    Float,
    Integer,
    Boolean,
    Text,
    UniqueConstraint,
    CheckConstraint,
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


# ============== Enums ==============

class StopSource(str, PyEnum):
    manual = "manual"
    auto = "auto"


class LegMethod(str, PyEnum):
    routing = "routing"
    haversine = "haversine"


class ApiKeyKind(str, PyEnum):
    publishable = "publishable"
    secret = "secret"


class UserRole(str, PyEnum):
    user = "user"
    org_admin = "org_admin"


class SavedLocationSource(str, PyEnum):
    manual = "manual"
    auto_dwell = "auto_dwell"
    stop_start = "stop_start"


class SpeedSource(str, PyEnum):
    device = "device"
    computed = "computed"
    unknown = "unknown"


# ============== Organization Models ==============

class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    dwell_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    max_save_speed_mph: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    apply_speed_filter_to_drove_via: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    api_keys: Mapped[list["OrgApiKey"]] = relationship("OrgApiKey", back_populates="organization")
    allowed_origins: Mapped[list["OrgAllowedOrigin"]] = relationship(
        "OrgAllowedOrigin", back_populates="organization"
    )
    external_users: Mapped[list["ExternalUser"]] = relationship(
        "ExternalUser", back_populates="organization"
    )
    webhooks: Mapped[list["OrgWebhook"]] = relationship("OrgWebhook", back_populates="organization")

    __table_args__ = (
        CheckConstraint("dwell_minutes >= 5 AND dwell_minutes <= 30", name="ck_org_dwell_range"),
        CheckConstraint("max_save_speed_mph >= 5 AND max_save_speed_mph <= 45", name="ck_org_speed_range"),
    )


class OrgApiKey(Base):
    __tablename__ = "org_api_keys"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False, index=True
    )
    kind: Mapped[ApiKeyKind] = mapped_column(Enum(ApiKeyKind, name="api_key_kind"), nullable=False)
    prefix: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    key_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    last4: Mapped[str] = mapped_column(String(4), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    organization: Mapped["Organization"] = relationship("Organization", back_populates="api_keys")


class OrgAllowedOrigin(Base):
    __tablename__ = "org_allowed_origins"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False, index=True
    )
    origin: Mapped[str] = mapped_column(String(500), nullable=False)

    organization: Mapped["Organization"] = relationship(
        "Organization", back_populates="allowed_origins"
    )

    __table_args__ = (UniqueConstraint("org_id", "origin", name="uq_org_origin"),)


class ExternalUser(Base):
    __tablename__ = "external_users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False, index=True
    )
    external_user_id: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    organization: Mapped["Organization"] = relationship(
        "Organization", back_populates="external_users"
    )
    workdays: Mapped[list["Workday"]] = relationship("Workday", back_populates="external_user")

    __table_args__ = (UniqueConstraint("org_id", "external_user_id", name="uq_org_external_user"),)


# ============== Webhook Models ==============

class OrgWebhook(Base):
    __tablename__ = "org_webhooks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(String(2000), nullable=False)
    secret_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    events: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    organization: Mapped["Organization"] = relationship("Organization", back_populates="webhooks")
    deliveries: Mapped[list["WebhookDelivery"]] = relationship(
        "WebhookDelivery", back_populates="webhook"
    )


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    webhook_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_webhooks.id"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    response_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    webhook: Mapped["OrgWebhook"] = relationship("OrgWebhook", back_populates="deliveries")


# ============== User Models ==============

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    apple_user_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True, unique=True)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role"), default=UserRole.user, nullable=False
    )
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=True, index=True
    )
    dwell_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    max_save_speed_mph: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    apply_speed_filter_to_drove_via: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    workdays: Mapped[list["Workday"]] = relationship(
        "Workday", back_populates="user", foreign_keys="Workday.user_id"
    )

    __table_args__ = (
        CheckConstraint("dwell_minutes >= 5 AND dwell_minutes <= 30", name="ck_user_dwell_range"),
        CheckConstraint("max_save_speed_mph >= 5 AND max_save_speed_mph <= 45", name="ck_user_speed_range"),
    )


# ============== Workday Models ==============

class Workday(Base):
    __tablename__ = "workdays"
    __table_args__ = (
        UniqueConstraint("user_id", "date", name="uq_user_date"),
        UniqueConstraint("external_user_id", "date", name="uq_external_user_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True
    )
    external_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("external_users.id"), nullable=True, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped["User | None"] = relationship(
        "User", back_populates="workdays", foreign_keys=[user_id]
    )
    external_user: Mapped["ExternalUser | None"] = relationship(
        "ExternalUser", back_populates="workdays", foreign_keys=[external_user_id]
    )
    stops: Mapped[list["Stop"]] = relationship(
        "Stop", back_populates="workday", order_by="Stop.seq"
    )
    legs: Mapped[list["Leg"]] = relationship("Leg", back_populates="workday")
    saved_locations: Mapped[list["SavedLocation"]] = relationship(
        "SavedLocation", back_populates="workday", order_by="SavedLocation.arrived_at"
    )
    position_points: Mapped[list["PositionPoint"]] = relationship(
        "PositionPoint", back_populates="workday", order_by="PositionPoint.recorded_at"
    )


class Stop(Base):
    __tablename__ = "stops"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workday_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workdays.id"), nullable=False, index=True
    )
    saved_location_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("saved_locations.id"), nullable=True, index=True
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    arrived_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    left_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy_m: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    source: Mapped[StopSource] = mapped_column(
        Enum(StopSource, name="stop_source"), default=StopSource.manual
    )

    workday: Mapped["Workday"] = relationship("Workday", back_populates="stops")
    saved_location: Mapped["SavedLocation | None"] = relationship(
        "SavedLocation", back_populates="stop", foreign_keys=[saved_location_id]
    )


class Leg(Base):
    __tablename__ = "legs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workday_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workdays.id"), nullable=False, index=True
    )
    from_stop_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stops.id"), nullable=False
    )
    to_stop_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("stops.id"), nullable=False
    )
    from_location_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("saved_locations.id"), nullable=True
    )
    to_location_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("saved_locations.id"), nullable=True
    )
    miles: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    method: Mapped[LegMethod] = mapped_column(Enum(LegMethod, name="leg_method"), nullable=False)

    workday: Mapped["Workday"] = relationship("Workday", back_populates="legs")
    from_stop: Mapped["Stop"] = relationship("Stop", foreign_keys=[from_stop_id])
    to_stop: Mapped["Stop"] = relationship("Stop", foreign_keys=[to_stop_id])
    from_location: Mapped["SavedLocation | None"] = relationship(
        "SavedLocation", foreign_keys=[from_location_id]
    )
    to_location: Mapped["SavedLocation | None"] = relationship(
        "SavedLocation", foreign_keys=[to_location_id]
    )
    passed_addresses: Mapped[list["PassedAddress"]] = relationship(
        "PassedAddress", back_populates="leg", order_by="PassedAddress.seq"
    )


# ============== Saved Location Models ==============

class SavedLocation(Base):
    """
    Primary location tracking - manually saved, auto-dwell detected, or stop-linked.
    These are the main timeline items the user sees.
    """
    __tablename__ = "saved_locations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workday_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workdays.id"), nullable=False, index=True
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    arrived_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    left_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy_m: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    source: Mapped[SavedLocationSource] = mapped_column(
        Enum(SavedLocationSource, name="saved_location_source"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    workday: Mapped["Workday"] = relationship("Workday", back_populates="saved_locations")
    stop: Mapped["Stop | None"] = relationship(
        "Stop", back_populates="saved_location", uselist=False,
        foreign_keys="Stop.saved_location_id"
    )


# ============== Position Tracking Models ==============

class PositionPoint(Base):
    """
    Raw GPS position points uploaded from the client.
    Used for dwell detection and building the passed_addresses trail.
    Idempotent by client_point_id.
    """
    __tablename__ = "position_points"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workday_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workdays.id"), nullable=False, index=True
    )
    client_point_id: Mapped[str] = mapped_column(String(100), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy_m: Mapped[float] = mapped_column(Float, nullable=False)
    device_speed_mps: Mapped[float | None] = mapped_column(Float, nullable=True)
    speed_mps: Mapped[float | None] = mapped_column(Float, nullable=True)
    speed_source: Mapped[SpeedSource | None] = mapped_column(
        Enum(SpeedSource, name="speed_source"), nullable=True
    )
    is_slow: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    processed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    workday: Mapped["Workday"] = relationship("Workday", back_populates="position_points")

    __table_args__ = (
        UniqueConstraint("workday_id", "client_point_id", name="uq_workday_client_point_id"),
    )


class PassedAddress(Base):
    """
    Secondary detail - addresses passed while driving between saved locations.
    Shown as collapsed 'Drove via' under each leg.
    """
    __tablename__ = "passed_addresses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workday_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workdays.id"), nullable=False, index=True
    )
    leg_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legs.id"), nullable=True, index=True
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    street: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    workday: Mapped["Workday"] = relationship("Workday")
    leg: Mapped["Leg | None"] = relationship("Leg", back_populates="passed_addresses")
