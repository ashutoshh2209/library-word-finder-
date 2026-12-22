"""Tests for printable SVG QR sticker endpoint."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.scripts.seed import DEMO_CC_BY_ISBN, DEMO_CC_BY_NC_ISBN, seed_database

UNINDEXED_ISBN = "9780201633610"
INVALID_ISBN = "9780306406150"


def _settings(tmp_path: Path, *, commercial_mode: bool = False) -> Settings:
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'qr.db').as_posix()}",
        index_dir=tmp_path / "indexes",
        catalog_path=tmp_path / "missing.json",
        commercial_mode=commercial_mode,
        public_app_url="https://pageindex.example.com/",
    )


def test_qr_svg_valid_and_encodes_trusted_origin(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    seed_database(settings, include_demo=True)

    with TestClient(create_app(settings)) as client:
        # Even if a caller attempts a redirect query param, it must be ignored.
        resp = client.get(f"/api/books/{DEMO_CC_BY_ISBN}/qr.svg?redirect=https://evil.example")
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("image/svg+xml")
        assert resp.headers["cache-control"] == "public, max-age=86400"
        assert resp.headers["x-content-type-options"] == "nosniff"

        svg_text = resp.text
        root = ET.fromstring(svg_text)
        assert root.tag.endswith("svg")
        expected_target = f"https://pageindex.example.com/?isbn={DEMO_CC_BY_ISBN}"
        assert expected_target in svg_text
        assert "evil.example" not in svg_text


def test_qr_svg_error_codes_and_commercial_gate(tmp_path: Path) -> None:
    settings = _settings(tmp_path, commercial_mode=True)
    seed_database(settings, include_demo=True)

    with TestClient(create_app(settings)) as client:
        assert client.get(f"/api/books/{INVALID_ISBN}/qr.svg").status_code == 400
        assert client.get(f"/api/books/{UNINDEXED_ISBN}/qr.svg").status_code == 404
        assert client.get(f"/api/books/{DEMO_CC_BY_NC_ISBN}/qr.svg").status_code == 403
        assert client.get(f"/api/books/{DEMO_CC_BY_ISBN}/qr.svg").status_code == 200
