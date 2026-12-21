"""Tests for request-ID propagation, security headers, and safe request logs."""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'mw.db').as_posix()}",
        index_dir=tmp_path / "indexes",
        catalog_path=tmp_path / "missing.json",
    )


def test_security_headers_and_generated_request_id(tmp_path: Path) -> None:
    with TestClient(create_app(_settings(tmp_path))) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        req_id = resp.headers["x-request-id"]
        assert uuid.UUID(req_id).version == 4


def test_reuses_valid_request_id_and_replaces_invalid(tmp_path: Path) -> None:
    with TestClient(create_app(_settings(tmp_path))) as client:
        custom = "client-req_123.abc"
        ok = client.get("/api/health", headers={"X-Request-ID": custom})
        assert ok.headers["x-request-id"] == custom

        bad = client.get("/api/health", headers={"X-Request-ID": "bad header value\r\n!"})
        returned = bad.headers["x-request-id"]
        assert returned != "bad header value\r\n!"
        assert uuid.UUID(returned).version == 4


def test_safe_structured_logging_omits_query_string(tmp_path: Path, caplog) -> None:
    caplog.set_level(logging.INFO, logger="pageindex.api")
    with TestClient(create_app(_settings(tmp_path))) as client:
        resp = client.get(
            "/api/books?coverage_tier=full_index",
            headers={"X-Request-ID": "log-check-01"},
        )
        assert resp.status_code == 200

    api_logs = [json.loads(r.message) for r in caplog.records if r.name == "pageindex.api"]
    assert len(api_logs) >= 1
    entry = api_logs[-1]
    assert entry["method"] == "GET"
    assert entry["path"] == "/api/books"
    assert entry["status"] == 200
    assert entry["request_id"] == "log-check-01"
    assert isinstance(entry["duration_ms"], (int, float))
    assert "coverage_tier" not in json.dumps(entry)
    assert "client_ip" not in entry
