"""Unit tests for database URL normalization and Settings origin parsing."""

from __future__ import annotations

import pytest

from backend.app.config import Settings
from backend.app.db import get_engine, normalize_database_url


@pytest.mark.parametrize(
    "raw,expected",
    [
        (
            "postgres://user:pass@ep-example.neon.tech/neondb?sslmode=require",
            "postgresql+psycopg://user:pass@ep-example.neon.tech/neondb?sslmode=require",
        ),
        (
            "postgresql://user:pass@host:5432/app",
            "postgresql+psycopg://user:pass@host:5432/app",
        ),
        (
            "postgresql+psycopg://user:pass@host:5432/app",
            "postgresql+psycopg://user:pass@host:5432/app",
        ),
        (
            "postgresql+asyncpg://user:pass@host:5432/app",
            "postgresql+asyncpg://user:pass@host:5432/app",
        ),
        (
            "  sqlite:///./data/catalog.db  ",
            "sqlite:///./data/catalog.db",
        ),
    ],
)
def test_normalize_database_url(raw: str, expected: str) -> None:
    assert normalize_database_url(raw) == expected


def test_get_engine_enables_pre_ping_for_postgres() -> None:
    eng = get_engine("postgres://user:pass@localhost:5432/testdb")
    try:
        assert eng.dialect.name == "postgresql"
        assert eng.dialect.driver == "psycopg"
        assert eng.pool._pre_ping is True
    finally:
        eng.dispose()


def test_allowed_origins_drops_empties_and_never_defaults_to_wildcard() -> None:
    default_settings = Settings()
    assert "*" not in default_settings.allowed_origins_list
    assert len(default_settings.allowed_origins_list) >= 1

    custom = Settings(allowed_origins=" https://app.example.com , , https://demo.workers.dev , ")
    assert custom.allowed_origins_list == [
        "https://app.example.com",
        "https://demo.workers.dev",
    ]
