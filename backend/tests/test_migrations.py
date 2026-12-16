"""Tests for Alembic migrations."""

import subprocess
import pytest
from sqlalchemy import create_engine, text


def get_test_db_url() -> str:
    """Get the test database URL with psycopg2 driver."""
    import os
    url = os.environ.get(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/mileage_tracker_test"
    )
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


class TestAlembicMigrations:
    """Tests for Alembic migrations running cleanly."""

    def test_migrations_upgrade_on_empty_database(self):
        """
        Verify that 'alembic upgrade head' runs successfully on an empty database.
        
        This catches issues like DuplicateObject errors from ENUM types.
        """
        url = get_test_db_url()
        engine = create_engine(url)
        
        # Drop all tables and types to simulate an empty database
        with engine.connect() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
            conn.execute(text("GRANT ALL ON SCHEMA public TO postgres"))
            conn.execute(text("GRANT ALL ON SCHEMA public TO public"))
            conn.commit()
        
        # Run alembic upgrade head
        import os
        env = os.environ.copy()
        env["DATABASE_URL"] = url.replace("postgresql+psycopg2://", "postgresql://")
        
        result = subprocess.run(
            ["alembic", "upgrade", "head"],
            cwd=str(__file__).rsplit("/tests/", 1)[0],
            env=env,
            capture_output=True,
            text=True,
        )
        
        assert result.returncode == 0, f"Alembic upgrade failed:\nstdout: {result.stdout}\nstderr: {result.stderr}"

    def test_migrations_downgrade_upgrade_idempotent(self):
        """
        Verify that migrations can be downgraded and upgraded again.
        """
        url = get_test_db_url()
        
        import os
        env = os.environ.copy()
        env["DATABASE_URL"] = url.replace("postgresql+psycopg2://", "postgresql://")
        cwd = str(__file__).rsplit("/tests/", 1)[0]
        
        # First ensure we're at head
        result = subprocess.run(
            ["alembic", "upgrade", "head"],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Initial upgrade failed: {result.stderr}"
        
        # Downgrade to base
        result = subprocess.run(
            ["alembic", "downgrade", "base"],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Downgrade failed: {result.stderr}"
        
        # Upgrade again - this should work without DuplicateObject errors
        result = subprocess.run(
            ["alembic", "upgrade", "head"],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Re-upgrade failed: {result.stderr}"
