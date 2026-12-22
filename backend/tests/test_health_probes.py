"""Tests for split /api/health/live and /api/health/ready probe endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


def test_health_live_and_ready_ok(tmp_path: Path) -> None:
    idx_dir = tmp_path / "indexes"
    idx_dir.mkdir()
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'probe.db').as_posix()}",
        index_dir=idx_dir,
        catalog_path=tmp_path / "missing.json",
    )

    with TestClient(create_app(settings)) as client:
        live = client.get("/api/health/live")
        assert live.status_code == 200
        assert live.json() == {"status": "ok"}

        ready = client.get("/api/health/ready")
        assert ready.status_code == 200
        assert ready.json() == {"status": "ok", "database": "ok", "index_dir": "ok"}


def test_health_ready_returns_503_when_index_dir_missing_without_leaking_path(tmp_path: Path) -> None:
    missing_dir = tmp_path / "does_not_exist"
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'probe2.db').as_posix()}",
        index_dir=missing_dir,
        catalog_path=tmp_path / "missing.json",
    )

    with TestClient(create_app(settings)) as client:
        ready = client.get("/api/health/ready")
        assert ready.status_code == 503
        assert ready.json() == {
            "status": "not_ready",
            "database": "ok",
            "index_dir": "unavailable",
        }
        assert str(tmp_path) not in ready.text


def test_health_ready_returns_503_on_db_failure(tmp_path: Path, monkeypatch) -> None:
    idx_dir = tmp_path / "indexes"
    idx_dir.mkdir()
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'probe3.db').as_posix()}",
        index_dir=idx_dir,
        catalog_path=tmp_path / "missing.json",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        # Simulate broken DB execute by disposing engine and monkeypatching execute.
        from sqlalchemy.orm import Session

        original_execute = Session.execute

        def boom(self, statement, *args, **kwargs):
            if str(statement).strip().upper() == "SELECT 1":
                raise RuntimeError("simulated database outage")
            return original_execute(self, statement, *args, **kwargs)

        monkeypatch.setattr(Session, "execute", boom)
        ready = client.get("/api/health/ready")
        assert ready.status_code == 503
        assert ready.json()["database"] == "unavailable"
        assert "simulated database outage" not in ready.text
        # Liveness probe stays 200 (zero DB call)
        assert client.get("/api/health/live").status_code == 200
