"""Stdlib-only live smoke verifier for deployed or local PageIndex instances.

Usage:
    python scripts/verify_live.py --api-url https://pageindex-api.onrender.com \
        --frontend-url https://pageindex-word-finder.<account>.workers.dev \
        --origin https://pageindex-word-finder.<account>.workers.dev
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import urllib.error
import urllib.request
from typing import Any

REQUIRED_INDEX_KEYS = {
    "schema_version",
    "normalizer_version",
    "ocr_version",
    "isbn13",
    "source_type",
    "license",
    "total_pages",
    "page_labels",
    "page_hashes",
    "page_token_counts",
    "terms",
}


def _http_get(
    url: str,
    headers: dict[str, str] | None = None,
    method: str = "GET",
) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read()


def _validate_non_consumptive(payload: dict[str, Any]) -> str | None:
    keys = set(payload.keys())
    if keys != REQUIRED_INDEX_KEYS:
        return f"key mismatch (missing={sorted(REQUIRED_INDEX_KEYS - keys)}, extra={sorted(keys - REQUIRED_INDEX_KEYS)})"
    total_pages = payload["total_pages"]
    if not isinstance(total_pages, int) or isinstance(total_pages, bool) or total_pages < 0:
        return "total_pages must be a non-negative integer"
    for arr_key in ("page_labels", "page_hashes", "page_token_counts"):
        arr = payload[arr_key]
        if not isinstance(arr, list) or len(arr) != total_pages:
            return f"{arr_key} length must equal total_pages ({total_pages})"
    terms = payload["terms"]
    if not isinstance(terms, dict):
        return "terms must be an object"
    for term, postings in terms.items():
        if not isinstance(term, str) or not isinstance(postings, list):
            return f"invalid posting list for term {term!r}"
        for entry in postings:
            if (
                not isinstance(entry, list)
                or len(entry) != 2
                or not all(isinstance(v, int) and not isinstance(v, bool) for v in entry)
            ):
                return f"non-consumptive violation in term {term!r}: {entry!r}"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify a running PageIndex backend (and optional frontend) deployment.",
    )
    parser.add_argument("--api-url", required=True, help="Base API URL (no trailing slash required).")
    parser.add_argument("--frontend-url", default=None, help="Optional deployed frontend URL to check.")
    parser.add_argument("--origin", default=None, help="Optional Origin header to verify CORS headers.")
    parser.add_argument(
        "--unindexed-isbn",
        default="9780201633610",
        help="Valid ISBN-13 expected to return 404 book_not_indexed (default: 9780201633610).",
    )
    parser.add_argument(
        "--test-write",
        action="store_true",
        help="Also send one POST /api/books/<unindexed-isbn>/request (disabled by default).",
    )
    args = parser.parse_args(argv)

    api = args.api_url.rstrip("/")
    failures = 0

    def report(ok: bool, name: str, detail: str) -> None:
        nonlocal failures
        prefix = "PASS" if ok else "FAIL"
        if not ok:
            failures += 1
        print(f"[{prefix}] {name}: {detail}")

    # 1. GET /api/health
    status, _hdrs, body = _http_get(f"{api}/api/health")
    try:
        health = json.loads(body.decode("utf-8"))
    except Exception:
        health = {}
    report(
        status == 200 and health.get("status") == "ok",
        "health",
        f"HTTP {status}, body={health}",
    )

    # 2. GET /api/books
    book_headers = {"Origin": args.origin} if args.origin else {}
    status, hdrs, body = _http_get(f"{api}/api/books", headers=book_headers)
    seeded_isbn: str | None = None
    try:
        books = json.loads(body.decode("utf-8"))
        full_books = [b for b in books if isinstance(b, dict) and b.get("coverage_tier") == "full_index"]
        if full_books:
            seeded_isbn = str(full_books[0]["isbn13"])
    except Exception:
        books = []
        full_books = []

    cors_ok = True
    cors_detail = ""
    if args.origin:
        allow_origin = hdrs.get("access-control-allow-origin", "")
        cors_ok = allow_origin == args.origin
        cors_detail = f", ACAO={allow_origin!r}"
    report(
        status == 200 and len(full_books) >= 1 and cors_ok,
        "books",
        f"HTTP {status}, full_index={len(full_books)}{cors_detail}",
    )

    # 3. GET /api/books/<seeded>/index (gzip, ETag, contract, 304)
    if seeded_isbn:
        idx_headers = {"Accept-Encoding": "gzip"}
        if args.origin:
            idx_headers["Origin"] = args.origin
        status, hdrs, raw = _http_get(f"{api}/api/books/{seeded_isbn}/index", headers=idx_headers)
        encoding = hdrs.get("content-encoding", "")
        etag = hdrs.get("etag", "")
        cache_control = hdrs.get("cache-control", "")
        expose = hdrs.get("access-control-expose-headers", "")

        contract_err: str | None = None
        if status == 200:
            try:
                decoded = gzip.decompress(raw) if "gzip" in encoding.lower() else raw
                payload = json.loads(decoded.decode("utf-8"))
                contract_err = _validate_non_consumptive(payload)
            except Exception as exc:
                contract_err = f"failed to decode/parse index: {exc}"

        expose_ok = True
        if args.origin:
            expose_tokens = {t.strip().lower() for t in expose.split(",") if t.strip()}
            expose_ok = "etag" in expose_tokens

        report(
            status == 200
            and bool(etag)
            and "immutable" in cache_control.lower()
            and "gzip" in encoding.lower()
            and contract_err is None
            and expose_ok,
            "index_fetch",
            f"HTTP {status}, encoding={encoding!r}, etag={bool(etag)}, "
            f"immutable={'immutable' in cache_control.lower()}, "
            f"contract={'ok' if contract_err is None else contract_err}"
            + (f", expose={expose!r}" if args.origin else ""),
        )

        if etag:
            reval_status, _rhdrs, _rbody = _http_get(
                f"{api}/api/books/{seeded_isbn}/index",
                headers={"If-None-Match": etag, "Accept-Encoding": "gzip"},
            )
            report(reval_status == 304, "index_304", f"HTTP {reval_status} with If-None-Match")
    else:
        report(False, "index_fetch", "no full_index book found to test")

    # 4. Invalid ISBN check digit -> 400
    status, _hdrs, _body = _http_get(f"{api}/api/books/1234567890123")
    report(status == 400, "invalid_isbn", f"HTTP {status} (expected 400)")

    # 5. Unindexed valid ISBN -> 404 with request_count
    status, _hdrs, body = _http_get(f"{api}/api/books/{args.unindexed_isbn}")
    try:
        missing = json.loads(body.decode("utf-8"))
    except Exception:
        missing = {}
    report(
        status == 404 and "request_count" in missing,
        "unindexed_isbn",
        f"HTTP {status}, body={missing}",
    )

    if args.test_write:
        w_status, _whdrs, w_body = _http_get(
            f"{api}/api/books/{args.unindexed_isbn}/request",
            method="POST",
        )
        try:
            w_json = json.loads(w_body.decode("utf-8"))
        except Exception:
            w_json = {}
        report(
            w_status == 200 and isinstance(w_json.get("request_count"), int),
            "request_write",
            f"HTTP {w_status}, body={w_json}",
        )

    # 6. Optional frontend checks
    if args.frontend_url:
        fe = args.frontend_url.rstrip("/")
        f_status, f_hdrs, f_body = _http_get(f"{fe}/")
        f_ct = f_hdrs.get("content-type", "")
        report(
            f_status == 200 and "html" in f_ct.lower() and b"<div id=\"root\"" in f_body,
            "frontend_root",
            f"HTTP {f_status}, content-type={f_ct!r}",
        )
        m_status, m_hdrs, _m_body = _http_get(f"{fe}/manifest.webmanifest")
        report(
            m_status == 200,
            "frontend_manifest",
            f"HTTP {m_status}, content-type={m_hdrs.get('content-type', '')!r}",
        )

    print(f"\nSummary: {'ALL CHECKS PASSED' if failures == 0 else f'{failures} CHECK(S) FAILED'}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
