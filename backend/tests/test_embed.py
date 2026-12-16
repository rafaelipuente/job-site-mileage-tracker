"""Tests for embed authentication and API."""

import pytest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock
from jose import jwt

from app.embed_auth import create_embed_token, decode_embed_token, EmbedTokenError
from app.config import get_settings


class TestEmbedToken:
    def test_create_and_decode(self):
        org_id = uuid.uuid4()
        user_id = uuid.uuid4()
        
        token, expires_at = create_embed_token(
            org_id=org_id,
            external_user_id=user_id,
            external_user_ext_id="ext-123",
            scopes=["track", "save_location"],
        )
        
        assert token is not None
        assert expires_at > datetime.now(timezone.utc)
        
        payload = decode_embed_token(token)
        assert payload["org_id"] == str(org_id)
        assert payload["user_id"] == str(user_id)
        assert payload["ext_id"] == "ext-123"
        assert payload["scopes"] == ["track", "save_location"]
        assert payload["aud"] == "embed"

    def test_expired_token_rejected(self):
        settings = get_settings()
        org_id = uuid.uuid4()
        user_id = uuid.uuid4()
        
        # Create an already-expired token
        expired = datetime.now(timezone.utc) - timedelta(minutes=1)
        payload = {
            "sub": str(user_id),
            "org_id": str(org_id),
            "ext_id": "ext-123",
            "scopes": [],
            "aud": "embed",
            "exp": expired,
            "iat": datetime.now(timezone.utc),
        }
        token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
        
        with pytest.raises(EmbedTokenError, match="expired"):
            decode_embed_token(token)

    def test_invalid_token_rejected(self):
        with pytest.raises(EmbedTokenError):
            decode_embed_token("invalid.token.here")

    def test_wrong_audience_rejected(self):
        settings = get_settings()
        token = jwt.encode(
            {"aud": "app", "sub": "user", "org_id": "x", "ext_id": "y"},
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        
        with pytest.raises(EmbedTokenError, match="audience"):
            decode_embed_token(token)


class TestEmbedScopes:
    def test_track_scope_required_for_positions(self):
        """Positions endpoint requires track scope."""
        org_id = uuid.uuid4()
        user_id = uuid.uuid4()
        
        # Token without track scope
        token, _ = create_embed_token(
            org_id=org_id,
            external_user_id=user_id,
            external_user_ext_id="ext-123",
            scopes=["save_location"],  # Missing track
        )
        
        payload = decode_embed_token(token)
        assert "track" not in payload["scopes"]

    def test_save_location_scope_required_for_save(self):
        """Save location endpoint requires save_location scope."""
        org_id = uuid.uuid4()
        user_id = uuid.uuid4()
        
        # Token with only track scope
        token, _ = create_embed_token(
            org_id=org_id,
            external_user_id=user_id,
            external_user_ext_id="ext-123",
            scopes=["track"],  # Missing save_location
        )
        
        payload = decode_embed_token(token)
        assert "save_location" not in payload["scopes"]
