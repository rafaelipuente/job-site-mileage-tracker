"""Organization management endpoints for org admins."""

from datetime import datetime, timezone
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import CurrentUser
from app.database import get_db
from app.models import (
    Organization, OrgApiKey, OrgAllowedOrigin, OrgWebhook,
    ApiKeyKind, UserRole,
)
from app.schemas import (
    OrganizationCreate, OrganizationResponse,
    ApiKeyCreate, ApiKeyResponse, ApiKeyCreatedResponse,
    AllowedOriginCreate, AllowedOriginResponse,
    WebhookCreate, WebhookResponse, WebhookCreatedResponse,
    MessageResponse,
)
from app.services.api_keys import generate_api_key, hash_api_key
from app.services.webhooks import generate_webhook_secret, hash_webhook_secret

router = APIRouter(prefix="/organizations", tags=["organizations"])


def require_org_admin(user: CurrentUser) -> None:
    """Ensure the current user is an org admin."""
    if user.role != UserRole.org_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organization admin access required",
        )
    if not user.org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with an organization",
        )


# ============== Organization ==============

@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
async def create_organization(
    org_data: OrganizationCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Create a new organization. The creating user becomes org_admin."""
    if current_user.org_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already associated with an organization",
        )
    
    org = Organization(name=org_data.name)
    db.add(org)
    db.flush()
    
    # Make the user an org admin
    current_user.org_id = org.id
    current_user.role = UserRole.org_admin
    
    db.commit()
    db.refresh(org)
    
    return org


@router.get("/me", response_model=OrganizationResponse)
async def get_my_organization(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Get the current user's organization."""
    require_org_admin(current_user)
    
    org = db.query(Organization).filter(Organization.id == current_user.org_id).first()
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )
    
    return org


# ============== API Keys ==============

@router.post("/api-keys", response_model=ApiKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    key_data: ApiKeyCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Create a new API key for the organization.
    
    The full key is returned only once and cannot be retrieved again.
    """
    require_org_admin(current_user)
    
    kind = ApiKeyKind(key_data.kind)
    full_key, prefix, last4 = generate_api_key(kind, key_data.is_test)
    key_hash = hash_api_key(full_key)
    
    api_key = OrgApiKey(
        org_id=current_user.org_id,
        kind=kind,
        prefix=prefix,
        key_hash=key_hash,
        last4=last4,
    )
    db.add(api_key)
    db.commit()
    db.refresh(api_key)
    
    return ApiKeyCreatedResponse(
        id=api_key.id,
        kind=api_key.kind.value,
        prefix=api_key.prefix,
        last4=api_key.last4,
        created_at=api_key.created_at,
        revoked_at=api_key.revoked_at,
        key=full_key,
    )


@router.get("/api-keys", response_model=list[ApiKeyResponse])
async def list_api_keys(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """List all API keys for the organization."""
    require_org_admin(current_user)
    
    keys = (
        db.query(OrgApiKey)
        .filter(OrgApiKey.org_id == current_user.org_id)
        .order_by(OrgApiKey.created_at.desc())
        .all()
    )
    
    return [
        ApiKeyResponse(
            id=k.id,
            kind=k.kind.value,
            prefix=k.prefix,
            last4=k.last4,
            created_at=k.created_at,
            revoked_at=k.revoked_at,
        )
        for k in keys
    ]


@router.post("/api-keys/{key_id}/revoke", response_model=ApiKeyResponse)
async def revoke_api_key(
    key_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Revoke an API key."""
    require_org_admin(current_user)
    
    api_key = (
        db.query(OrgApiKey)
        .filter(
            OrgApiKey.id == key_id,
            OrgApiKey.org_id == current_user.org_id,
        )
        .first()
    )
    
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        )
    
    if api_key.revoked_at:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="API key is already revoked",
        )
    
    api_key.revoked_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(api_key)
    
    return ApiKeyResponse(
        id=api_key.id,
        kind=api_key.kind.value,
        prefix=api_key.prefix,
        last4=api_key.last4,
        created_at=api_key.created_at,
        revoked_at=api_key.revoked_at,
    )


# ============== Allowed Origins ==============

@router.post("/allowed-origins", response_model=AllowedOriginResponse, status_code=status.HTTP_201_CREATED)
async def add_allowed_origin(
    origin_data: AllowedOriginCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Add an allowed origin for CORS."""
    require_org_admin(current_user)
    
    existing = (
        db.query(OrgAllowedOrigin)
        .filter(
            OrgAllowedOrigin.org_id == current_user.org_id,
            OrgAllowedOrigin.origin == origin_data.origin,
        )
        .first()
    )
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Origin is already allowed",
        )
    
    allowed_origin = OrgAllowedOrigin(
        org_id=current_user.org_id,
        origin=origin_data.origin,
    )
    db.add(allowed_origin)
    db.commit()
    db.refresh(allowed_origin)
    
    return allowed_origin


@router.get("/allowed-origins", response_model=list[AllowedOriginResponse])
async def list_allowed_origins(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """List all allowed origins for the organization."""
    require_org_admin(current_user)
    
    origins = (
        db.query(OrgAllowedOrigin)
        .filter(OrgAllowedOrigin.org_id == current_user.org_id)
        .all()
    )
    
    return origins


@router.delete("/allowed-origins/{origin_id}", response_model=MessageResponse)
async def remove_allowed_origin(
    origin_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Remove an allowed origin."""
    require_org_admin(current_user)
    
    origin = (
        db.query(OrgAllowedOrigin)
        .filter(
            OrgAllowedOrigin.id == origin_id,
            OrgAllowedOrigin.org_id == current_user.org_id,
        )
        .first()
    )
    
    if not origin:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Allowed origin not found",
        )
    
    db.delete(origin)
    db.commit()
    
    return MessageResponse(message="Origin removed")


# ============== Webhooks ==============

@router.post("/webhooks", response_model=WebhookCreatedResponse, status_code=status.HTTP_201_CREATED)
async def create_webhook(
    webhook_data: WebhookCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """
    Create a new webhook.
    
    The signing secret is returned only once and cannot be retrieved again.
    """
    require_org_admin(current_user)
    
    secret = generate_webhook_secret()
    secret_hash = hash_webhook_secret(secret)
    
    webhook = OrgWebhook(
        org_id=current_user.org_id,
        url=webhook_data.url,
        secret_hash=secret_hash,
        events=webhook_data.events,
        active=True,
    )
    db.add(webhook)
    db.commit()
    db.refresh(webhook)
    
    return WebhookCreatedResponse(
        id=webhook.id,
        url=webhook.url,
        events=webhook.events,
        active=webhook.active,
        created_at=webhook.created_at,
        secret=secret,
    )


@router.get("/webhooks", response_model=list[WebhookResponse])
async def list_webhooks(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """List all webhooks for the organization."""
    require_org_admin(current_user)
    
    webhooks = (
        db.query(OrgWebhook)
        .filter(OrgWebhook.org_id == current_user.org_id)
        .order_by(OrgWebhook.created_at.desc())
        .all()
    )
    
    return webhooks


@router.delete("/webhooks/{webhook_id}", response_model=MessageResponse)
async def delete_webhook(
    webhook_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Delete a webhook."""
    require_org_admin(current_user)
    
    webhook = (
        db.query(OrgWebhook)
        .filter(
            OrgWebhook.id == webhook_id,
            OrgWebhook.org_id == current_user.org_id,
        )
        .first()
    )
    
    if not webhook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Webhook not found",
        )
    
    db.delete(webhook)
    db.commit()
    
    return MessageResponse(message="Webhook deleted")
