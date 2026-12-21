"""Tests for /api/books filtering, sorting, pagination, and /api/stats."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app
from backend.scripts.seed import (
    DEMO_CC_BY_ISBN,
    DEMO_CC_BY_NC_ISBN,
    DEMO_METADATA_ONLY_ISBN,
    seed_database,
)

UNINDEXED_ISBN = "9780201633610"


def _settings(tmp_path: Path, *, commercial_mode: bool = False) -> Settings:
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'cat.db').as_posix()}",
        index_dir=tmp_path / "indexes",
        catalog_path=tmp_path / "missing.json",
        commercial_mode=commercial_mode,
    )


def test_books_search_sort_and_pagination_headers(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    seed_database(settings, include_demo=True)

    with TestClient(create_app(settings)) as client:
        # Default list returns array + X-Total-Count header
        all_resp = client.get("/api/books")
        assert all_resp.status_code == 200
        assert all_resp.headers["x-total-count"] == "3"
        assert len(all_resp.json()) == 3

        # Case-insensitive query by title
        q_resp = client.get("/api/books?q=distributed")
        assert q_resp.status_code == 200
        assert q_resp.headers["x-total-count"] == "1"
        assert [b["isbn13"] for b in q_resp.json()] == [DEMO_CC_BY_NC_ISBN]

        # Query by hyphenated ISBN-13
        isbn_resp = client.get("/api/books?q=978-0-306-40615-7")
        assert isbn_resp.status_code == 200
        assert [b["isbn13"] for b in isbn_resp.json()] == [DEMO_CC_BY_ISBN]

        # Sort by page count descending (metadata_only has 272 pp., algo has 6, distributed has 4)
        pages_resp = client.get("/api/books?sort=pages")
        assert pages_resp.status_code == 200
        assert [b["isbn13"] for b in pages_resp.json()] == [
            DEMO_METADATA_ONLY_ISBN,
            DEMO_CC_BY_ISBN,
            DEMO_CC_BY_NC_ISBN,
        ]

        # Sort by recent
        recent_resp = client.get("/api/books?sort=recent")
        assert recent_resp.status_code == 200
        assert len(recent_resp.json()) == 3

        # Pagination: limit + offset preserve full X-Total-Count
        p1 = client.get("/api/books?sort=pages&limit=2&offset=0")
        p2 = client.get("/api/books?sort=pages&limit=2&offset=2")
        assert p1.headers["x-total-count"] == "3"
        assert p2.headers["x-total-count"] == "3"
        assert len(p1.json()) == 2
        assert len(p2.json()) == 1
        assert p2.json()[0]["isbn13"] == DEMO_CC_BY_NC_ISBN

        # Invalid pagination bounds -> 422
        assert client.get("/api/books?limit=0").status_code == 422
        assert client.get("/api/books?limit=999").status_code == 422
        assert client.get("/api/books?offset=-1").status_code == 422


def test_catalog_stats_respects_commercial_mode(tmp_path: Path) -> None:
    open_settings = _settings(tmp_path, commercial_mode=False)
    seed_database(open_settings, include_demo=True)

    with TestClient(create_app(open_settings)) as client:
        client.post(f"/api/books/{UNINDEXED_ISBN}/request")
        client.post(f"/api/books/{UNINDEXED_ISBN}/request")
        stats = client.get("/api/stats")
        assert stats.status_code == 200
        assert stats.json() == {
            "commercial_mode": False,
            "total_books": 3,
            "by_coverage_tier": {"full_index": 2, "metadata_only": 1},
            "by_license": {"CC-BY-4.0": 2, "CC-BY-NC-4.0": 1},
            "commercial_allowed_count": 2,
            "total_missing_requests": 2,
        }

    comm_settings = _settings(tmp_path, commercial_mode=True)
    with TestClient(create_app(comm_settings)) as client:
        stats = client.get("/api/stats")
        assert stats.status_code == 200
        assert stats.json() == {
            "commercial_mode": True,
            "total_books": 2,
            "by_coverage_tier": {"full_index": 1, "metadata_only": 1},
            "by_license": {"CC-BY-4.0": 2},
            "commercial_allowed_count": 2,
            "total_missing_requests": 2,
        }
