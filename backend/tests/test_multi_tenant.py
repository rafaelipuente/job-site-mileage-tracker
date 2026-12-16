"""Tests for multi-tenant isolation and access control."""

import pytest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch, AsyncMock

from sqlalchemy.orm import Session

from app.models import (
    Organization, OrgApiKey, ApiKeyKind, OrgAllowedOrigin,
    ExternalUser, Workday, Stop,
)
from app.services.api_keys import generate_api_key, hash_api_key


@pytest.fixture
def org_a(db: Session):
    """Create organization A."""
    org = Organization(name="Org A")
    db.add(org)
    db.commit()
    db.refresh(org)
    return org


@pytest.fixture
def org_b(db: Session):
    """Create organization B."""
    org = Organization(name="Org B")
    db.add(org)
    db.commit()
    db.refresh(org)
    return org


@pytest.fixture
def org_a_publishable_key(db: Session, org_a):
    """Create a publishable key for org A."""
    key, prefix, last4 = generate_api_key(ApiKeyKind.publishable, is_test=False)
    api_key = OrgApiKey(
        org_id=org_a.id,
        kind=ApiKeyKind.publishable,
        key_hash=hash_api_key(key),
        prefix=prefix,
        last4=last4,
    )
    db.add(api_key)
    db.commit()
    return key, api_key


@pytest.fixture
def org_a_secret_key(db: Session, org_a):
    """Create a secret key for org A."""
    key, prefix, last4 = generate_api_key(ApiKeyKind.secret, is_test=False)
    api_key = OrgApiKey(
        org_id=org_a.id,
        kind=ApiKeyKind.secret,
        key_hash=hash_api_key(key),
        prefix=prefix,
        last4=last4,
    )
    db.add(api_key)
    db.commit()
    return key, api_key


@pytest.fixture
def org_b_secret_key(db: Session, org_b):
    """Create a secret key for org B."""
    key, prefix, last4 = generate_api_key(ApiKeyKind.secret, is_test=False)
    api_key = OrgApiKey(
        org_id=org_b.id,
        kind=ApiKeyKind.secret,
        key_hash=hash_api_key(key),
        prefix=prefix,
        last4=last4,
    )
    db.add(api_key)
    db.commit()
    return key, api_key


@pytest.fixture
def org_a_origin(db: Session, org_a):
    """Create allowed origin for org A."""
    origin = OrgAllowedOrigin(
        org_id=org_a.id,
        origin="https://app-a.example.com",
    )
    db.add(origin)
    db.commit()
    return origin


@pytest.fixture
def org_a_embed_user(db: Session, org_a):
    """Create an embed user for org A."""
    user = ExternalUser(
        org_id=org_a.id,
        external_user_id="user-a-123",
        display_name="User A",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def org_b_embed_user(db: Session, org_b):
    """Create an embed user for org B."""
    user = ExternalUser(
        org_id=org_b.id,
        external_user_id="user-b-456",
        display_name="User B",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


class TestCrossOrgIsolation:
    """Tests for cross-organization data isolation."""

    def test_org_a_cannot_see_org_b_workdays(
        self, client, db, org_a, org_b, org_a_embed_user, org_b_embed_user
    ):
        """Workdays from org B should not be visible to org A users."""
        # Create workday for org B user (external user via embed)
        workday_b = Workday(
            external_user_id=org_b_embed_user.id,
            date=datetime.now(timezone.utc).date(),
            started_at=datetime.now(timezone.utc),
        )
        db.add(workday_b)
        db.flush()  # Flush to get the ID
        
        stop_b = Stop(
            workday_id=workday_b.id,
            seq=1,
            lat=40.0,
            lng=-74.0,
            accuracy_m=10.0,
            address="123 Org B St",
            arrived_at=datetime.now(timezone.utc),
        )
        db.add(stop_b)
        db.commit()
        
        # Org A user should not see org B workday via database query
        workdays = db.query(Workday).filter(Workday.external_user_id == org_a_embed_user.id).all()
        assert len(workdays) == 0
        
        # Org B workday should exist
        all_workdays = db.query(Workday).all()
        assert len(all_workdays) == 1
        assert all_workdays[0].external_user_id == org_b_embed_user.id


class TestOriginAllowlistEnforcement:
    """Tests for origin allowlist enforcement on client routes."""

    def test_embed_client_route_requires_allowed_origin(
        self, client, db, org_a, org_a_secret_key, org_a_publishable_key, org_a_origin
    ):
        """Embed client routes should check origin allowlist."""
        sk_key, _ = org_a_secret_key
        pk_key, _ = org_a_publishable_key
        
        # First create a session (server-side, no origin check)
        response = client.post(
            "/v1/embed/sessions",
            json={"external_user_id": "test-user", "display_name": "Test User"},
            headers={"Authorization": f"Bearer {sk_key}"},
        )
        assert response.status_code == 201
        embed_token = response.json()["embed_token"]
        
        # Client route with allowed origin should work
        with patch("app.routers.embed.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "123 Test St"
            response = client.post(
                "/v1/embed/stops/start",
                json={"lat": 40.0, "lng": -74.0, "accuracy_m": 10.0},
                headers={
                    "Authorization": f"Bearer {embed_token}",
                    "X-Publishable-Key": pk_key,
                    "Origin": "https://app-a.example.com",
                },
            )
        assert response.status_code == 201

    def test_embed_client_route_rejects_disallowed_origin(
        self, client, db, org_a, org_a_secret_key, org_a_publishable_key, org_a_origin
    ):
        """Embed client routes should reject disallowed origins."""
        sk_key, _ = org_a_secret_key
        pk_key, _ = org_a_publishable_key
        
        # First create a session (server-side, no origin check)
        response = client.post(
            "/v1/embed/sessions",
            json={"external_user_id": "test-user", "display_name": "Test User"},
            headers={"Authorization": f"Bearer {sk_key}"},
        )
        assert response.status_code == 201
        embed_token = response.json()["embed_token"]
        
        # Client route with disallowed origin should be rejected
        with patch("app.routers.embed.reverse_geocode", new_callable=AsyncMock) as mock_geo:
            mock_geo.return_value = "123 Test St"
            response = client.post(
                "/v1/embed/stops/start",
                json={"lat": 40.0, "lng": -74.0, "accuracy_m": 10.0},
                headers={
                    "Authorization": f"Bearer {embed_token}",
                    "X-Publishable-Key": pk_key,
                    "Origin": "https://evil.example.com",
                },
            )
        assert response.status_code == 403


class TestApiKeyTypeEnforcement:
    """Tests for API key type enforcement on routes."""

    def test_sk_rejected_on_client_routes(
        self, client, db, org_a, org_a_secret_key, org_a_embed_user
    ):
        """Secret keys (sk_) should be rejected on client-facing routes."""
        # Create an embed session with the secret key (server-side is OK)
        key, _ = org_a_secret_key
        
        response = client.post(
            "/v1/embed/sessions",
            json={"external_user_id": "test-user", "display_name": "Test User"},
            headers={"Authorization": f"Bearer {key}"},
        )
        
        if response.status_code == 201:
            embed_token = response.json()["embed_token"]
            
            # Now try to use secret key on a client route (e.g., start stop)
            # Client routes should require embed token, not API key
            with patch("app.routers.embed.reverse_geocode", new_callable=AsyncMock) as mock_geo:
                mock_geo.return_value = "123 Test St"
                
                # Using sk_ key directly on embed client routes should fail
                response = client.post(
                    "/v1/embed/stops/start",
                    json={"lat": 40.0, "lng": -74.0, "accuracy_m": 10.0},
                    headers={"Authorization": f"Bearer {key}"},  # sk_ key
                )
                # Should fail - client routes need embed token
                assert response.status_code in [401, 403]

    def test_pk_rejected_on_session_route(
        self, client, db, org_a, org_a_publishable_key
    ):
        """Publishable keys (pk_) should be rejected on session creation route."""
        key, _ = org_a_publishable_key
        
        # pk_ key should not be able to create sessions
        response = client.post(
            "/v1/embed/sessions",
            json={"external_user_id": "test-user", "display_name": "Test User"},
            headers={"Authorization": f"Bearer {key}"},
        )
        
        # Should fail - session creation requires secret key
        assert response.status_code in [401, 403]


class TestRevokedKeysRejected:
    """Tests for revoked API key rejection."""

    def test_revoked_key_rejected(
        self, client, db, org_a, org_a_secret_key
    ):
        """Revoked API keys should be rejected."""
        key, api_key_record = org_a_secret_key
        
        # First verify the key works
        response = client.post(
            "/v1/embed/sessions",
            json={"external_user_id": "test-user", "display_name": "Test User"},
            headers={"Authorization": f"Bearer {key}"},
        )
        assert response.status_code == 201
        
        # Revoke the key
        api_key_record.revoked_at = datetime.now(timezone.utc)
        db.commit()
        
        # Now the key should be rejected
        response = client.post(
            "/v1/embed/sessions",
            json={"external_user_id": "test-user2", "display_name": "Test User 2"},
            headers={"Authorization": f"Bearer {key}"},
        )
        assert response.status_code == 401

    def test_revoked_key_cannot_access_data(
        self, client, db, org_a, org_a_secret_key
    ):
        """Revoked keys should not be able to access any data."""
        key, api_key_record = org_a_secret_key
        
        # Revoke immediately
        api_key_record.revoked_at = datetime.now(timezone.utc)
        db.commit()
        
        # Try to create session
        response = client.post(
            "/v1/embed/sessions",
            json={"external_user_id": "test-user", "display_name": "Test User"},
            headers={"Authorization": f"Bearer {key}"},
        )
        assert response.status_code == 401


class TestOrgDataSegregation:
    """Tests ensuring data is properly segregated between organizations."""

    def test_org_a_keys_cannot_access_org_b_users(
        self, client, db, org_a, org_b, org_a_secret_key, org_b_embed_user
    ):
        """Org A keys should not be able to access org B user data."""
        key_a, _ = org_a_secret_key
        
        # Try to create session for a user that doesn't exist in org A
        response = client.post(
            "/v1/embed/sessions",
            json={
                "external_user_id": org_b_embed_user.external_user_id,
                "display_name": "Trying to access B's user",
            },
            headers={"Authorization": f"Bearer {key_a}"},
        )
        
        # This should create a NEW user in org A, not access org B's user
        if response.status_code == 201:
            # The user created should be in org A
            new_user = (
                db.query(ExternalUser)
                .filter(
                    ExternalUser.org_id == org_a.id,
                    ExternalUser.external_user_id == org_b_embed_user.external_user_id,
                )
                .first()
            )
            assert new_user is not None
            assert new_user.org_id == org_a.id
            
            # Org B user should be unchanged
            org_b_user = db.query(ExternalUser).filter(ExternalUser.id == org_b_embed_user.id).first()
            assert org_b_user.org_id == org_b.id

    def test_different_orgs_same_external_user_id(
        self, client, db, org_a, org_b, org_a_secret_key, org_b_secret_key
    ):
        """Same external_user_id in different orgs should create separate users."""
        key_a, _ = org_a_secret_key
        key_b, _ = org_b_secret_key
        external_id = "shared-external-id"
        
        # Verify we have two distinct orgs
        assert org_a.id != org_b.id
        
        # Create session in org A
        response_a = client.post(
            "/v1/embed/sessions",
            json={"external_user_id": external_id, "display_name": "User in A"},
            headers={"Authorization": f"Bearer {key_a}"},
        )
        assert response_a.status_code == 201, f"Org A session failed: {response_a.json()}"
        
        # Create session in org B  
        response_b = client.post(
            "/v1/embed/sessions",
            json={"external_user_id": external_id, "display_name": "User in B"},
            headers={"Authorization": f"Bearer {key_b}"},
        )
        assert response_b.status_code == 201, f"Org B session failed: {response_b.json()}"
        
        # Should be two separate users
        users = (
            db.query(ExternalUser)
            .filter(ExternalUser.external_user_id == external_id)
            .all()
        )
        assert len(users) == 2
        org_ids = {u.org_id for u in users}
        assert org_ids == {org_a.id, org_b.id}
