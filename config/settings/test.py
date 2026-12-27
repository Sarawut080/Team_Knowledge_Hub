"""Test settings (runs against local PostgreSQL 17 test_team_hub by default)."""
import os

from .base import *  # noqa: F401, F403

DEBUG = False
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
ASYNC_FILE_INDEXING = False
BACKEND_API_KEY = "test-secret-api-key"
TEAM_PASSCODE = ""
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

if os.getenv("TEST_USE_SQLITE") == "1":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
        }
    }
