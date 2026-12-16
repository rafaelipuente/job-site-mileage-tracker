"""API key generation and verification utilities."""

import hashlib
import secrets
from datetime import datetime

from app.config import get_settings
from app.models import ApiKeyKind


def generate_api_key(kind: ApiKeyKind, is_test: bool = False) -> tuple[str, str, str]:
    """
    Generate a new API key.
    
    Returns:
        (full_key, prefix, last4) - full key shown once, prefix for lookup, last4 for display
    """
    env = "test" if is_test else "live"
    prefix_map = {
        ApiKeyKind.publishable: f"pk_{env}_",
        ApiKeyKind.secret: f"sk_{env}_",
    }
    prefix = prefix_map[kind]
    
    random_part = secrets.token_urlsafe(32)
    full_key = f"{prefix}{random_part}"
    last4 = random_part[-4:]
    
    return full_key, prefix, last4


def hash_api_key(key: str) -> str:
    """
    Hash an API key for storage.
    Uses SHA-256 with a pepper for additional security.
    """
    settings = get_settings()
    peppered = f"{settings.api_key_pepper}{key}"
    return hashlib.sha256(peppered.encode()).hexdigest()


def verify_api_key(key: str, stored_hash: str) -> bool:
    """Verify an API key against its stored hash."""
    return hash_api_key(key) == stored_hash


def parse_api_key(key: str) -> tuple[str, ApiKeyKind, bool] | None:
    """
    Parse an API key to extract its components.
    
    Returns:
        (prefix, kind, is_test) or None if invalid format
    """
    if key.startswith("pk_live_"):
        return "pk_live_", ApiKeyKind.publishable, False
    elif key.startswith("pk_test_"):
        return "pk_test_", ApiKeyKind.publishable, True
    elif key.startswith("sk_live_"):
        return "sk_live_", ApiKeyKind.secret, False
    elif key.startswith("sk_test_"):
        return "sk_test_", ApiKeyKind.secret, True
    return None
