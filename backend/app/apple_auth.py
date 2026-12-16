"""
Sign in with Apple authentication module.

Verifies Apple identity tokens against Apple's JWKS endpoint.
Uses python-jose for JWT operations (already a project dependency).
"""

import time
from functools import lru_cache
from typing import TypedDict

import httpx
from jose import jwt, JWTError
from jose.exceptions import JWTClaimsError, ExpiredSignatureError

APPLE_JWKS_URL = "https://appleid.apple.com/auth/keys"
APPLE_ISSUER = "https://appleid.apple.com"


class AppleTokenClaims(TypedDict):
    """Claims from a verified Apple identity token."""

    sub: str
    email: str | None
    email_verified: bool | None
    is_private_email: bool | None
    real_user_status: int | None


class AppleTokenError(Exception):
    """Error verifying Apple identity token."""

    pass


_jwks_cache: dict | None = None
_jwks_cache_time: float = 0
JWKS_CACHE_TTL = 3600


def _get_apple_jwks() -> dict:
    """Fetch and cache Apple's JWKS."""
    global _jwks_cache, _jwks_cache_time
    
    now = time.time()
    if _jwks_cache is not None and (now - _jwks_cache_time) < JWKS_CACHE_TTL:
        return _jwks_cache
    
    response = httpx.get(APPLE_JWKS_URL, timeout=10)
    response.raise_for_status()
    _jwks_cache = response.json()
    _jwks_cache_time = now
    return _jwks_cache


def _get_signing_key(token: str, jwks: dict) -> dict:
    """Get the signing key from JWKS that matches the token's kid."""
    unverified_header = jwt.get_unverified_header(token)
    kid = unverified_header.get("kid")
    
    if not kid:
        raise AppleTokenError("Token missing 'kid' header")
    
    for key in jwks.get("keys", []):
        if key.get("kid") == kid:
            return key
    
    raise AppleTokenError(f"No matching key found for kid: {kid}")


def verify_apple_token(
    identity_token: str,
    client_id: str,
    nonce: str | None = None,
) -> AppleTokenClaims:
    """
    Verify an Apple identity token and return its claims.

    Args:
        identity_token: The JWT identity token from Sign in with Apple
        client_id: Your app's bundle identifier (e.g., com.yourcompany.yourapp)
        nonce: Optional nonce to verify (should match what was sent to Apple)

    Returns:
        AppleTokenClaims with the user's sub (Apple user ID) and email

    Raises:
        AppleTokenError: If the token is invalid, expired, or verification fails
    """
    try:
        jwks = _get_apple_jwks()
        signing_key = _get_signing_key(identity_token, jwks)

        decoded = jwt.decode(
            identity_token,
            signing_key,
            algorithms=["RS256"],
            audience=client_id,
            issuer=APPLE_ISSUER,
            options={
                "require_sub": True,
                "require_iat": True,
                "require_exp": True,
                "verify_aud": True,
                "verify_iss": True,
                "verify_exp": True,
            },
        )

        if nonce is not None and decoded.get("nonce") != nonce:
            raise AppleTokenError("Nonce mismatch")

        return AppleTokenClaims(
            sub=decoded["sub"],
            email=decoded.get("email"),
            email_verified=decoded.get("email_verified"),
            is_private_email=decoded.get("is_private_email"),
            real_user_status=decoded.get("real_user_status"),
        )

    except ExpiredSignatureError as e:
        raise AppleTokenError("Token expired") from e
    except JWTClaimsError as e:
        raise AppleTokenError(f"Invalid claims: {e}") from e
    except JWTError as e:
        raise AppleTokenError(f"Invalid token: {e}") from e
    except httpx.HTTPError as e:
        raise AppleTokenError(f"Failed to fetch Apple JWKS: {e}") from e
    except Exception as e:
        raise AppleTokenError(f"Token verification failed: {e}") from e
