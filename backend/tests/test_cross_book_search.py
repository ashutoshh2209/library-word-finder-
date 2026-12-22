"""Tests for cross-book search via BookTermSummary rows."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.models import BookTermSummary
from backend.scripts.seed import DEMO_CC_BY_ISBN, DEMO_CC_BY_NC_ISBN, seed_database


def _settings(tmp_path: Path, *, commercial_mode: bool = False) -> Settings:
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'xbook.db').as_posix()}",
        index_dir=tmp_path / "indexes",
        catalog_path=tmp_path / "missing.json",
        commercial_mode=commercial_mode,
    )


def test_cross_book_search_single_multi_all_any_and_empty(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    seed_database(settings, include_demo=True)

    with TestClient(create_app(settings)) as client:
        # Single-term hits CC-BY algorithms demo book
        r_algo = client.get("/api/search?q=Algorithms")
        assert r_algo.status_code == 200
        body = r_algo.json()
        assert body["normalized_terms"] == ["algorithm"]
        assert body["total_matches"] == 1
        assert body["results"][0]["isbn13"] == DEMO_CC_BY_ISBN
        assert body["results"][0]["total_hits"] == 3

        # Multi-term across both demo books: ALL returns 0, ANY returns 2
        r_all = client.get("/api/search?q=algorithm+consensus&mode=all")
        assert r_all.status_code == 200
        assert r_all.json()["total_matches"] == 0

        r_any = client.get("/api/search?q=algorithm+consensus&mode=any")
        assert r_any.status_code == 200
        any_isbns = {item["isbn13"] for item in r_any.json()["results"]}
        assert any_isbns == {DEMO_CC_BY_ISBN, DEMO_CC_BY_NC_ISBN}

        # Empty / stopword-only query returns empty safely
        r_stop = client.get("/api/search?q=the+and+of")
        assert r_stop.status_code == 200
        assert r_stop.json()["normalized_terms"] == []
        assert r_stop.json()["results"] == []


def test_cross_book_search_respects_commercial_mode_and_seed_idempotency(tmp_path: Path) -> None:
    settings = _settings(tmp_path, commercial_mode=True)
    seed_database(settings, include_demo=True)

    app1 = create_app(settings)
    with TestClient(app1) as client:
        with app1.state.session_factory() as db:
            count_first = db.scalar(select(func.count()).select_from(BookTermSummary))
        assert count_first and count_first > 0

        # Non-commercial book ("consensus") must be excluded in COMMERCIAL_MODE=true
        resp = client.get("/api/search?q=consensus")
        assert resp.status_code == 200
        assert resp.json()["total_matches"] == 0

        # Commercial-friendly book ("algorithm") still returned
        resp2 = client.get("/api/search?q=algorithm")
        assert resp2.status_code == 200
        assert [r["isbn13"] for r in resp2.json()["results"]] == [DEMO_CC_BY_ISBN]

    # Re-seed must produce identical row count (no duplicates)
    seed_database(settings, include_demo=True)
    app2 = create_app(settings)
    with TestClient(app2) as client:
        with app2.state.session_factory() as db:
            count_second = db.scalar(select(func.count()).select_from(BookTermSummary))
        assert count_second == count_first
