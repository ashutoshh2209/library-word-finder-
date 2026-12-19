"""Automated tests for the FastAPI backend, licensing gates, caching, and seeding."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.app.config import Settings, is_license_commercial_allowed
from backend.app.main import create_app
from backend.app.models import Book, Chapter, IndexRequest
from backend.scripts.seed import (
    DEMO_CC_BY_ISBN,
    DEMO_CC_BY_NC_ISBN,
    DEMO_METADATA_ONLY_ISBN,
    seed_database,
)
from indexer.build_index import validate_index_payload
from indexer.normalize import NORMALIZER_VERSION

UNINDEXED_VALID_ISBN = "9780201633610"
INVALID_ISBN = "9780306406150"


def _make_settings(
    tmp_path: Path,
    *,
    commercial_mode: bool = False,
    rate_limit: int = 10,
) -> Settings:
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'test_catalog.db').as_posix()}",
        index_dir=tmp_path / "indexes",
        catalog_path=tmp_path / "missing_catalog.json",
        commercial_mode=commercial_mode,
        request_rate_limit_per_min=rate_limit,
    )


def test_health_reports_seeded_count(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    seed_database(settings, include_demo=True)

    with TestClient(create_app(settings)) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body == {
            "status": "ok",
            "commercial_mode": False,
            "books_indexed": 2,
            "normalizer_version": NORMALIZER_VERSION,
        }


def test_list_books_and_coverage_tier_filter(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    seed_database(settings, include_demo=True)

    with TestClient(create_app(settings)) as client:
        all_resp = client.get("/api/books")
        assert all_resp.status_code == 200
        all_books = all_resp.json()
        assert len(all_books) == 3

        full_resp = client.get("/api/books?coverage_tier=full_index")
        assert full_resp.status_code == 200
        full_isbns = {b["isbn13"] for b in full_resp.json()}
        assert full_isbns == {DEMO_CC_BY_ISBN, DEMO_CC_BY_NC_ISBN}

        meta_resp = client.get("/api/books?coverage_tier=metadata_only")
        assert meta_resp.status_code == 200
        meta_books = meta_resp.json()
        assert [b["isbn13"] for b in meta_books] == [DEMO_METADATA_ONLY_ISBN]
        assert meta_books[0]["index_url"] is None


def test_commercial_mode_filters_and_blocks_nc(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path, commercial_mode=True)
    seed_database(settings, include_demo=True)

    with TestClient(create_app(settings)) as client:
        list_resp = client.get("/api/books")
        assert list_resp.status_code == 200
        isbns = {b["isbn13"] for b in list_resp.json()}
        assert DEMO_CC_BY_ISBN in isbns
        assert DEMO_METADATA_ONLY_ISBN in isbns
        assert DEMO_CC_BY_NC_ISBN not in isbns

        nc_detail = client.get(f"/api/books/{DEMO_CC_BY_NC_ISBN}")
        assert nc_detail.status_code == 403
        assert nc_detail.json()["error"] == "license_restricted_in_commercial_mode"

        nc_index = client.get(f"/api/books/{DEMO_CC_BY_NC_ISBN}/index")
        assert nc_index.status_code == 403
        assert nc_index.json()["error"] == "license_restricted_in_commercial_mode"

        cc_by_index = client.get(f"/api/books/{DEMO_CC_BY_ISBN}/index")
        assert cc_by_index.status_code == 200
        validate_index_payload(cc_by_index.json())


@pytest.mark.parametrize(
    "license_name,expected",
    [
        ("CC-BY-4.0", True),
        ("cc-by-sa-4.0", True),
        ("CC-BY-ND-4.0", True),
        ("CC0-1.0", True),
        ("cc0", True),
        ("public domain", True),
        ("public_domain", True),
        ("publisher_agreement", True),
        ("CC-BY-NC-4.0", False),
        ("CC-BY-NC-SA-4.0", False),
        ("CC-BY-NC-ND-4.0", False),
        ("reference_license", False),
        ("unknown", False),
        ("", False),
        ("CC0-custom", False),
    ],
)
def test_is_license_commercial_allowed(license_name: str, expected: bool) -> None:
    assert is_license_commercial_allowed(license_name) is expected


def test_book_detail_full_metadata_invalid_and_unindexed(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    seed_database(settings, include_demo=True)

    with TestClient(create_app(settings)) as client:
        # Full-index book with chapters and index_url
        detail = client.get(f"/api/books/{DEMO_CC_BY_ISBN}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["isbn13"] == DEMO_CC_BY_ISBN
        assert body["index_url"] == f"/api/books/{DEMO_CC_BY_ISBN}/index"
        assert body["commercial_allowed"] is True
        assert body["request_count"] == 0
        assert [ch["title"] for ch in body["chapters"]] == [
            "Introduction",
            "Graph Traversal",
            "Dynamic Programming",
        ]

        # Metadata-only book has null index_url
        meta = client.get(f"/api/books/{DEMO_METADATA_ONLY_ISBN}")
        assert meta.status_code == 200
        assert meta.json()["index_url"] is None

        # Invalid ISBN checksum -> 400
        bad = client.get(f"/api/books/{INVALID_ISBN}")
        assert bad.status_code == 400

        # Valid unindexed ISBN -> 404 with request_count
        missing_before = client.get(f"/api/books/{UNINDEXED_VALID_ISBN}")
        assert missing_before.status_code == 404
        assert missing_before.json() == {
            "error": "book_not_indexed",
            "isbn13": UNINDEXED_VALID_ISBN,
            "request_count": 0,
        }

        req_resp = client.post(f"/api/books/{UNINDEXED_VALID_ISBN}/request")
        assert req_resp.status_code == 200
        missing_after = client.get(f"/api/books/{UNINDEXED_VALID_ISBN}")
        assert missing_after.status_code == 404
        assert missing_after.json()["request_count"] == 1


def test_index_endpoint_gzip_headers_etag_and_304(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    seed_database(settings, include_demo=True)

    with TestClient(create_app(settings)) as client:
        resp = client.get(f"/api/books/{DEMO_CC_BY_ISBN}/index")
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("application/json")
        assert resp.headers["content-encoding"] == "gzip"
        assert "immutable" in resp.headers["cache-control"]
        vary_tokens = {v.strip() for v in resp.headers["vary"].split(",")}
        assert "Accept-Encoding" in vary_tokens
        assert resp.headers["x-index-schema-version"] == "1.0"
        assert resp.headers["x-normalizer-version"] == NORMALIZER_VERSION

        etag = resp.headers["etag"]
        assert etag.startswith('"') and etag.endswith('"')

        # httpx TestClient transparently decompresses gzip for .json()
        payload = resp.json()
        validate_index_payload(payload)
        assert payload["isbn13"] == DEMO_CC_BY_ISBN
        assert payload["page_labels"] == ["i", "ii", "1", "2", "3", "4"]

        not_modified = client.get(
            f"/api/books/{DEMO_CC_BY_ISBN}/index",
            headers={"If-None-Match": etag},
        )
        assert not_modified.status_code == 304
        assert not_modified.headers["etag"] == etag
        assert "immutable" in not_modified.headers["cache-control"]
        assert not_modified.content == b""

        # Weak ETag match also returns 304
        weak_match = client.get(
            f"/api/books/{DEMO_CC_BY_ISBN}/index",
            headers={"If-None-Match": f"W/{etag}"},
        )
        assert weak_match.status_code == 304


@pytest.mark.parametrize(
    "bad_blob_path",
    [
        "../secret.gz",
        "..\\secret.gz",
    ],
)
def test_index_endpoint_rejects_path_traversal(tmp_path: Path, bad_blob_path: str) -> None:
    secret_file = tmp_path / "secret.gz"
    secret_file.write_bytes(b"secret")

    settings = _make_settings(tmp_path)
    seed_database(settings, include_demo=True)

    app = create_app(settings)
    with TestClient(app) as client:
        with app.state.session_factory() as db:
            book = db.scalar(select(Book).where(Book.isbn13 == DEMO_CC_BY_ISBN))
            assert book is not None
            book.index_blob_path = bad_blob_path
            db.commit()

        resp = client.get(f"/api/books/{DEMO_CC_BY_ISBN}/index")
        assert resp.status_code == 400
        assert resp.json()["error"] == "invalid_index_path"
        # Must not leak filesystem paths.
        assert str(tmp_path) not in resp.text

        # Absolute path outside INDEX_DIR is also rejected.
        with app.state.session_factory() as db:
            book = db.scalar(select(Book).where(Book.isbn13 == DEMO_CC_BY_ISBN))
            assert book is not None
            book.index_blob_path = str(secret_file)
            db.commit()

        abs_resp = client.get(f"/api/books/{DEMO_CC_BY_ISBN}/index")
        assert abs_resp.status_code == 400
        assert abs_resp.json()["error"] == "invalid_index_path"
        assert str(tmp_path) not in abs_resp.text


def test_request_endpoint_increments_validates_and_rate_limits(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path, rate_limit=2)
    seed_database(settings, include_demo=False)

    with TestClient(create_app(settings)) as client:
        r1 = client.post(f"/api/books/{UNINDEXED_VALID_ISBN}/request")
        assert r1.status_code == 200
        assert r1.json() == {
            "isbn13": UNINDEXED_VALID_ISBN,
            "request_count": 1,
            "status": "recorded",
        }

        r2 = client.post(f"/api/books/{UNINDEXED_VALID_ISBN}/request")
        assert r2.status_code == 200
        assert r2.json()["request_count"] == 2

        r3 = client.post(f"/api/books/{UNINDEXED_VALID_ISBN}/request")
        assert r3.status_code == 429
        assert "retry-after" in r3.headers
        assert int(r3.headers["retry-after"]) >= 1

    # Separate app with higher limit to test invalid ISBN -> 400
    settings_open = _make_settings(tmp_path / "open", rate_limit=10)
    with TestClient(create_app(settings_open)) as client:
        bad = client.post(f"/api/books/{INVALID_ISBN}/request")
        assert bad.status_code == 400


def test_seed_demo_is_idempotent_and_preserves_requests(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    first = seed_database(settings, include_demo=True)
    assert first.books_created == 3
    assert first.books_updated == 0

    app = create_app(settings)
    with TestClient(app) as client:
        client.post(f"/api/books/{UNINDEXED_VALID_ISBN}/request")
        client.post(f"/api/books/{UNINDEXED_VALID_ISBN}/request")

        with app.state.session_factory() as db:
            books_before = db.scalar(select(func.count()).select_from(Book))
            chapters_before = db.scalar(select(func.count()).select_from(Chapter))

    second = seed_database(settings, include_demo=True)
    assert second.books_created == 0
    assert second.books_updated == 3

    app2 = create_app(settings)
    with TestClient(app2) as client:
        with app2.state.session_factory() as db:
            books_after = db.scalar(select(func.count()).select_from(Book))
            chapters_after = db.scalar(select(func.count()).select_from(Chapter))
            req_row = db.get(IndexRequest, UNINDEXED_VALID_ISBN)
            assert books_after == books_before == 3
            assert chapters_after == chapters_before == 6
            assert req_row is not None
            assert req_row.request_count == 2
