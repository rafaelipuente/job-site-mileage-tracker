"""Tests to verify all modules can be imported without errors.

These tests catch missing dependencies and import-time errors that would
cause the app to fail on startup.
"""

import pytest


class TestModuleImports:
    """Test that all key modules can be imported."""

    def test_import_main(self):
        """Verify app.main can be imported without errors."""
        from app import main
        assert main.app is not None

    def test_import_models(self):
        """Verify app.models can be imported."""
        from app import models
        assert models.User is not None
        assert models.Workday is not None

    def test_import_auth(self):
        """Verify app.auth can be imported."""
        from app import auth
        assert auth.create_access_token is not None

    def test_import_apple_auth(self):
        """Verify app.apple_auth can be imported (uses python-jose)."""
        from app import apple_auth
        assert apple_auth.verify_apple_token is not None
        assert apple_auth.AppleTokenError is not None

    def test_import_database(self):
        """Verify app.database can be imported."""
        from app import database
        assert database.get_db is not None

    def test_import_routers(self):
        """Verify all routers can be imported."""
        from app.routers import auth, stops, days, organizations
        assert auth.router is not None
        assert stops.router is not None
        assert days.router is not None
        assert organizations.router is not None

    def test_import_services(self):
        """Verify services can be imported."""
        from app.services import geocoder, routing, webhooks
        assert geocoder is not None
        assert routing is not None
        assert webhooks is not None
