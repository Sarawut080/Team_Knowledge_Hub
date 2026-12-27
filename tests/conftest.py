"""Shared pytest fixtures for Team Knowledge Hub."""
from __future__ import annotations

import pytest
from django.db import connection

from apps.core.services.ws_ticket import reset_used_nonces


@pytest.fixture(autouse=True)
def isolated_media_root(tmp_path, settings):
    """Redirect MEDIA_ROOT to a clean temporary directory for every test."""
    settings.MEDIA_ROOT = tmp_path / "team-hub-files"
    settings.MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    settings.ASYNC_FILE_INDEXING = False
    reset_used_nonces()
    return settings.MEDIA_ROOT


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Ensure pg_trgm and pgcrypto extensions exist in the PostgreSQL test database."""
    with django_db_blocker.unblock():
        if connection.vendor == "postgresql":
            with connection.cursor() as cursor:
                cursor.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto";')
                cursor.execute('CREATE EXTENSION IF NOT EXISTS "pg_trgm";')


@pytest.fixture
def api_headers(settings):
    return {"HTTP_X_API_KEY": settings.BACKEND_API_KEY}
