import uuid
from datetime import datetime, date
from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field, field_validator


# ============== Auth Schemas ==============

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    name: str = Field(min_length=1, max_length=255)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class StopCreate(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy_m: float = Field(ge=0)
    # Optional so a phone can upload a tap that happened while offline.
    arrived_at: datetime | None = None
    local_date: date | None = None

    @field_validator("lat")
    @classmethod
    def validate_lat(cls, v: float) -> float:
        if not -90 <= v <= 90:
            raise ValueError("Latitude must be between -90 and 90")
        return v

    @field_validator("lng")
    @classmethod
    def validate_lng(cls, v: float) -> float:
        if not -180 <= v <= 180:
            raise ValueError("Longitude must be between -180 and 180")
        return v


class StopResponse(BaseModel):
    id: uuid.UUID
    seq: int
    arrived_at: datetime
    left_at: datetime | None
    lat: float
    lng: float
    accuracy_m: float
    address: str
    source: str

    model_config = {"from_attributes": True}


class LegResponse(BaseModel):
    id: uuid.UUID
    from_stop_id: uuid.UUID
    to_stop_id: uuid.UUID
    miles: Decimal
    method: str

    model_config = {"from_attributes": True}


class WorkdayResponse(BaseModel):
    id: uuid.UUID
    date: date
    started_at: datetime
    ended_at: datetime | None
    stops: list[StopResponse]
    legs: list[LegResponse]
    total_on_site_minutes: int
    total_miles: Decimal
    active_stop: StopResponse | None

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    message: str


# ============== Organization Schemas ==============

class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class OrganizationResponse(BaseModel):
    id: uuid.UUID
    name: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ============== API Key Schemas ==============

class ApiKeyCreate(BaseModel):
    kind: str = Field(pattern="^(publishable|secret)$")
    is_test: bool = False


class ApiKeyResponse(BaseModel):
    id: uuid.UUID
    kind: str
    prefix: str
    last4: str
    created_at: datetime
    revoked_at: datetime | None

    model_config = {"from_attributes": True}


class ApiKeyCreatedResponse(ApiKeyResponse):
    """Response when creating a key - includes the full key (shown only once)."""
    key: str


# ============== Allowed Origin Schemas ==============

class AllowedOriginCreate(BaseModel):
    origin: str = Field(min_length=1, max_length=500)


class AllowedOriginResponse(BaseModel):
    id: uuid.UUID
    origin: str

    model_config = {"from_attributes": True}


# ============== Embed Session Schemas ==============

class EmbedSessionCreate(BaseModel):
    external_user_id: str = Field(min_length=1, max_length=255)
    display_name: str = Field(min_length=1, max_length=255)


class EmbedSessionResponse(BaseModel):
    embed_token: str
    expires_at: datetime
    external_user_id: str


# ============== Webhook Schemas ==============

class WebhookCreate(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    events: list[str] = Field(min_length=1)
    
    @field_validator("events")
    @classmethod
    def validate_events(cls, v: list[str]) -> list[str]:
        valid_events = {"stop.started", "stop.ended", "leg.created"}
        for event in v:
            if event not in valid_events:
                raise ValueError(f"Invalid event type: {event}")
        return v


class WebhookResponse(BaseModel):
    id: uuid.UUID
    url: str
    events: list[str]
    active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class WebhookCreatedResponse(WebhookResponse):
    """Response when creating a webhook - includes the signing secret (shown only once)."""
    secret: str


# ============== Passed Address Schemas ==============

class PositionPoint(BaseModel):
    client_point_id: str = Field(min_length=1, max_length=100)
    recorded_at: datetime
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy_m: float = Field(ge=0)


class PositionBatchCreate(BaseModel):
    points: list[PositionPoint] = Field(min_length=1, max_length=100)


class PassedAddressResponse(BaseModel):
    id: uuid.UUID
    seq: int
    recorded_at: datetime
    lat: float
    lng: float
    address: str
    street: str | None

    model_config = {"from_attributes": True}


class LegWithAddressesResponse(LegResponse):
    """Leg response including passed addresses for the 'drove via' display."""
    passed_addresses: list[PassedAddressResponse]


class WorkdayWithAddressesResponse(WorkdayResponse):
    """Workday response including passed addresses under each leg."""
    legs: list[LegWithAddressesResponse]


# ============== Saved Location Schemas ==============

class SavedLocationSchema(BaseModel):
    id: uuid.UUID
    seq: int
    lat: float
    lng: float
    address: str
    source: str
    arrived_at: datetime
    left_at: datetime | None
    last_seen_at: datetime | None

    model_config = {"from_attributes": True}


class DroveViaSchema(BaseModel):
    address: str
    lat: float
    lng: float
    recorded_at: datetime


class LegWithDroveViaSchema(BaseModel):
    id: uuid.UUID
    from_stop_id: uuid.UUID
    to_stop_id: uuid.UUID
    miles: Decimal
    method: str
    drove_via: list[DroveViaSchema] = []

    model_config = {"from_attributes": True}


class WorkdayWithSavedLocationsResponse(BaseModel):
    id: uuid.UUID
    date: date
    started_at: datetime
    ended_at: datetime | None
    stops: list[StopResponse]
    legs: list[LegWithDroveViaSchema]
    saved_locations: list[SavedLocationSchema]
    total_on_site_minutes: int
    total_miles: Decimal
    active_stop: StopResponse | None

    model_config = {"from_attributes": True}
