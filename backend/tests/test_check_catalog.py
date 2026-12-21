"""Tests for scripts/check_catalog.py integrity verifier."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

from scripts.check_catalog import check_catalog

VALID_ISBN = "9780306406157"
VALID_ISBN_2 = "9780131103627"


def _write_valid_blob(path: Path, isbn13: str) -> None:
    payload = {
        "schema_version": "1.0",
        "normalizer_version": "1.0.0",
        "ocr_version": "none",
        "isbn13": isbn13,
        "source_type": "open_access",
        "license": "CC-BY-4.0",
        "total_pages": 1,
        "page_labels": ["1"],
        "page_hashes": ["abcd1234abcd1234"],
        "page_token_counts": [5],
        "terms": {"algorithm": [[0, 2]]},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(payload).encode("utf-8")))


def test_check_catalog_valid_entries_and_blob(tmp_path: Path) -> None:
    idx_dir = tmp_path / "indexes"
    _write_valid_blob(idx_dir / f"{VALID_ISBN}.idx.json.gz", VALID_ISBN)
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps(
            {
                "books": [
                    {
                        "isbn13": VALID_ISBN,
                        "title": "Open Book",
                        "author": "Author A",
                        "source_type": "open_access",
                        "license": "CC-BY-4.0",
                        "coverage_tier": "full_index",
                        "index_blob_path": f"{VALID_ISBN}.idx.json.gz",
                    },
                    {
                        "isbn13": VALID_ISBN_2,
                        "title": "NC Book",
                        "author": "Author B",
                        "source_type": "open_access",
                        "license": "CC-BY-NC-4.0",
                        "coverage_tier": "metadata_only",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    report = check_catalog(catalog, idx_dir)
    assert report.ok, report.errors
    assert report.total_entries == 2
    assert report.commercial_allowed_count == 1
    assert report.blobs_verified == 1


def test_check_catalog_detects_duplicates_bad_isbn_traversal_and_tampering(tmp_path: Path) -> None:
    idx_dir = tmp_path / "indexes"
    idx_dir.mkdir()
    # Tampered blob with forbidden snippet field
    bad_blob = idx_dir / f"{VALID_ISBN}.idx.json.gz"
    bad_blob.write_bytes(
        gzip.compress(json.dumps({"snippet": "forbidden prose"}).encode("utf-8"))
    )

    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps(
            [
                {
                    "isbn13": "9780306406150",  # bad check digit
                    "title": "Bad ISBN",
                    "author": "A",
                    "source_type": "open_access",
                    "license": "CC-BY-4.0",
                    "coverage_tier": "metadata_only",
                },
                {
                    "isbn13": VALID_ISBN_2,
                    "title": "Dup 1",
                    "author": "A",
                    "source_type": "invalid_source",
                    "license": "CC-BY-4.0",
                    "coverage_tier": "bad_tier",
                },
                {
                    "isbn13": VALID_ISBN_2,  # duplicate
                    "title": "Dup 2",
                    "author": "A",
                    "source_type": "open_access",
                    "license": "CC-BY-4.0",
                    "coverage_tier": "metadata_only",
                },
                {
                    "isbn13": VALID_ISBN,
                    "title": "Tampered Blob",
                    "author": "A",
                    "source_type": "open_access",
                    "license": "CC-BY-4.0",
                    "coverage_tier": "full_index",
                    "index_blob_path": f"{VALID_ISBN}.idx.json.gz",
                },
            ]
        ),
        encoding="utf-8",
    )
    report = check_catalog(catalog, idx_dir)
    assert not report.ok
    joined = "\n".join(report.errors)
    assert "check digit" in joined
    assert "duplicate ISBN-13" in joined
    assert "invalid coverage_tier" in joined
    assert "invalid source_type" in joined
    assert "invalid index blob" in joined

    # Traversal check
    trav_catalog = tmp_path / "trav.json"
    trav_catalog.write_text(
        json.dumps(
            [
                {
                    "isbn13": VALID_ISBN,
                    "title": "Escape",
                    "author": "A",
                    "source_type": "open_access",
                    "license": "CC-BY-4.0",
                    "coverage_tier": "full_index",
                    "index_blob_path": "../secret.idx.json.gz",
                }
            ]
        ),
        encoding="utf-8",
    )
    trav_report = check_catalog(trav_catalog, idx_dir)
    assert not trav_report.ok
    assert "escapes INDEX_DIR" in "\n".join(trav_report.errors)
