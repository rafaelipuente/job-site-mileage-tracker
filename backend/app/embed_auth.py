"""Embed authentication for SDK integration."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, status, Request, Header
from jose import JWTError, jwt, ExpiredSignatureError
from sqlalchemy.orm import Session


class EmbedTokenError(Exception):
    """Error when validating embed token."""
    pass

from app.config import get_settings
from app.database import get_db
from app.models import Organization, OrgApiKey, ExternalUser, OrgAllowedOrigin, ApiKeyKind
from app.services.api_keys import parse_api_key, verify_api_key


class EmbedTokenData:
    """Data extracted from a valid embed token."""
    
    def __init__(
        self,
        org_id: uuid.UUID,
        external_user_id: uuid.UUID,
        external_user_ext_id: str,
        scopes: list[str],
    ):
        self.org_id = org_id
        self.external_user_id = external_user_id
        self.external_user_ext_id = external_user_ext_id
        self.scopes = scopes


def create_embed_token(
    org_id: uuid.UUID,
    external_user_id: uuid.UUID,
    external_user_ext_id: str,
    scopes: list[str] | None = None,
) -> tuple[str, datetime]:
    """
    Create a short-lived embed token for SDK use.
    
    Returns:
        (token, expires_at)
    """
    settings = get_settings()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.embed_token_expire_minutes)
    
    payload = {
        "sub": str(external_user_id),
        "org_id": str(org_id),
        "ext_id": external_user_ext_id,
        "scopes": scopes or ["tracker:read", "tracker:write"],
        "aud": "embed",
        "exp": expires_at,
        "iat": datetime.now(timezone.utc),
    }
    
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_at


def decode_embed_token(token: str) -> dict:
    """
    Decode and validate an embed token.
    
    Returns payload dict if valid.
    Raises EmbedTokenError if invalid.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            audience="embed",
        )
        
        return {
            "org_id": payload["org_id"],
            "user_id": payload["sub"],
            "ext_id": payload["ext_id"],
            "scopes": payload.get("scopes", []),
            "aud": payload.get("aud"),
        }
    except ExpiredSignatureError:
        raise EmbedTokenError("Token has expired")
    except JWTError as e:
        if "audience" in str(e).lower():
            raise EmbedTokenError("Invalid audience")
        raise EmbedTokenError(f"Invalid token: {e}")
    except (ValueError, KeyError) as e:
        raise EmbedTokenError(f"Invalid token payload: {e}")


def verify_secret_key(
    db: Session,
    key: str,
) -> tuple[OrgApiKey, Organization] | None:
    """
    Verify a secret API key (sk_*) for server-to-server calls.
    
    Returns (api_key, organization) if valid, None otherwise.
    """
    parsed = parse_api_key(key)
    if not parsed:
        return None
    
    prefix, kind, is_test = parsed
    if kind != ApiKeyKind.secret:
        return None
    
    # Get all keys with this prefix (multiple orgs can have sk_live_ keys)
    api_keys = (
        db.query(OrgApiKey)
        .filter(
            OrgApiKey.prefix == prefix,
            OrgApiKey.revoked_at.is_(None),
        )
        .all()
    )
    
    # Check each key to find a matching hash
    for api_key in api_keys:
        if verify_api_key(key, api_key.key_hash):
            org = db.query(Organization).filter(Organization.id == api_key.org_id).first()
            if org:
                return api_key, org
    
    return None


def verify_publishable_key(
    db: Session,
    key: str,
) -> tuple[OrgApiKey, Organization] | None:
    """
    Verify a publishable API key (pk_*) for client-side calls.
    
    Returns (api_key, organization) if valid, None otherwise.
    """
    parsed = parse_api_key(key)
    if not parsed:
        return None
    
    prefix, kind, is_test = parsed
    if kind != ApiKeyKind.publishable:
        return None
    
    # Get all keys with this prefix (multiple orgs can have pk_live_ keys)
    api_keys = (
        db.query(OrgApiKey)
        .filter(
            OrgApiKey.prefix == prefix,
            OrgApiKey.revoked_at.is_(None),
        )
        .all()
    )
    
    # Check each key to find a matching hash
    for api_key in api_keys:
        if verify_api_key(key, api_key.key_hash):
            org = db.query(Organization).filter(Organization.id == api_key.org_id).first()
            if org:
                return api_key, org
    
    return None


def check_origin_allowed(db: Session, org_id: uuid.UUID, origin: str | None) -> bool:
    """Check if an origin is in the org's allowed origins list."""
    if not origin:
        return False
    
    allowed = (
        db.query(OrgAllowedOrigin)
        .filter(
            OrgAllowedOrigin.org_id == org_id,
            OrgAllowedOrigin.origin == origin,
        )
        .first()
    )
    
    return allowed is not None


async def get_embed_context(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
    x_publishable_key: Annotated[str | None, Header(alias="X-Publishable-Key")] = None,
    db: Session = Depends(get_db),
) -> tuple[EmbedTokenData, ExternalUser]:
    """
    Dependency that validates embed authentication.
    
    Requires:
    - Authorization: Bearer <embed_token>
    - X-Publishable-Key: pk_*
    - Origin header matching org's allowed origins
    
    Returns (token_data, external_user).
    """
    # Extract bearer token
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )
    
    token = authorization[7:]
    try:
        payload = decode_embed_token(token)
        token_data = EmbedTokenData(
            org_id=uuid.UUID(payload["org_id"]),
            external_user_id=uuid.UUID(payload["user_id"]),
            external_user_ext_id=payload["ext_id"],
            scopes=payload.get("scopes", []),
        )
    except EmbedTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
        )
    
    # Verify publishable key
    if not x_publishable_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Publishable-Key header",
        )
    
    pk_result = verify_publishable_key(db, x_publishable_key)
    if not pk_result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid publishable key",
        )
    
    api_key, org = pk_result
    
    # Verify token's org matches publishable key's org
    if token_data.org_id != org.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token organization does not match key organization",
        )
    
    # Check origin
    origin = request.headers.get("origin")
    if not check_origin_allowed(db, org.id, origin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Origin not allowed: {origin}",
        )
    
    # Get the external user
    external_user = (
        db.query(ExternalUser)
        .filter(ExternalUser.id == token_data.external_user_id)
        .first()
    )
    
    if not external_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="External user not found",
        )
    
    return token_data, external_user


EmbedContext = Annotated[tuple[EmbedTokenData, ExternalUser], Depends(get_embed_context)]
