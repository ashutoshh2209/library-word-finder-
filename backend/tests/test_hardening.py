"""Hardening tests for ETag lists, license parsing, window expiry, and bursts."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings, is_license_commercial_allowed
from backend.app.main import create_app
from backend.app.rate_limit import SlidingWindowRateLimiter
from backend.scripts.seed import DEMO_CC_BY_ISBN, seed_database

UNINDEXED_ISBN = "9780201633610"


def _settings(tmp_path: Path, *, commercial_mode: bool = False, rate_limit: int = 10) -> Settings:
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'harden.db').as_posix()}",
        index_dir=tmp_path / "indexes",
        catalog_path=tmp_path / "missing.json",
        commercial_mode=commercial_mode,
        request_rate_limit_per_min=rate_limit,
    )


def test_etag_comma_separated_weak_wildcard_and_mismatch(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    seed_database(settings, include_demo=True)

    with TestClient(create_app(settings)) as client:
        first = client.get(f"/api/books/{DEMO_CC_BY_ISBN}/index")
        assert first.status_code == 200
        etag = first.headers["etag"]

        # Comma-separated list containing matching weak ETag -> 304
        multi = client.get(
            f"/api/books/{DEMO_CC_BY_ISBN}/index",
            headers={"If-None-Match": f'"other-1", W/{etag}, "other-2"'},
        )
        assert multi.status_code == 304
        assert multi.headers["etag"] == etag

        # Wildcard * -> 304
        star = client.get(
            f"/api/books/{DEMO_CC_BY_ISBN}/index",
            headers={"If-None-Match": "*"},
        )
        assert star.status_code == 304

        # Non-matching ETag -> 200 with full body
        miss = client.get(
            f"/api/books/{DEMO_CC_BY_ISBN}/index",
            headers={"If-None-Match": '"does-not-match"'},
        )
        assert miss.status_code == 200
        assert miss.json()["isbn13"] == DEMO_CC_BY_ISBN


@pytest.mark.parametrize(
    "raw_license,expected",
    [
        ("  Public   Domain  ", True),
        ("CC_BY_SA_4.0", True),
        ("CC-BY/4.0", True),
        ("  cc0 / 1.0  ", True),
        ("Publisher Agreement", True),
        ("CC_BY_NC_4.0", False),
        ("custom-nc-license", False),
        ("CC-BY-4.0-extra-unknown", False),
        ("CC0-1.0-NC", False),
        ("   ", False),
    ],
)
def test_license_normalization_edge_cases(raw_license: str, expected: bool) -> None:
    assert is_license_commercial_allowed(raw_license) is expected


def test_rate_limiter_sliding_window_expires_cleanly() -> None:
    now = [100.0]
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60.0, time_func=lambda: now[0])

    assert limiter.allow("ip-1") == (True, 0)
    now[0] = 120.0
    assert limiter.allow("ip-1") == (True, 0)

    allowed, retry = limiter.allow("ip-1")
    assert allowed is False
    assert retry == 40  # first hit at t=100 expires at t=160

    # Advance past first hit expiry; one slot opens while t=120 remains active.
    now[0] = 160.1
    assert limiter.allow("ip-1") == (True, 0)
    allowed2, _ = limiter.allow("ip-1")
    assert allowed2 is False

    # Reset clears buckets immediately.
    limiter.reset()
    assert limiter.allow("ip-1") == (True, 0)


def test_concurrent_burst_requests_never_drop_counts(tmp_path: Path) -> None:
    limit = 6
    total_calls = 10
    settings = _settings(tmp_path, rate_limit=limit)
    seed_database(settings, include_demo=False)

    app = create_app(settings)
    with TestClient(app) as client:
        def send_one(_i: int) -> int:
            return client.post(f"/api/books/{UNINDEXED_ISBN}/request").status_code

        with ThreadPoolExecutor(max_workers=5) as pool:
            statuses = list(pool.map(send_one, range(total_calls)))

        assert statuses.count(200) == limit
        assert statuses.count(429) == total_calls - limit

        lookup = client.get(f"/api/books/{UNINDEXED_ISBN}")
        assert lookup.status_code == 404
        assert lookup.json()["request_count"] == limit
