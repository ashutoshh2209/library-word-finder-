"""Catalog integrity verifier for data/catalog.json and local index blobs.

Usage:
    python scripts/check_catalog.py [--catalog data/catalog.json] [--index-dir data/indexes]
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.config import is_license_commercial_allowed
from backend.app.models import COVERAGE_TIERS, SOURCE_TYPES
from indexer.build_index import validate_index_payload, validate_isbn13

REQUIRED_ENTRY_FIELDS = (
    "isbn13",
    "title",
    "author",
    "source_type",
    "license",
    "coverage_tier",
)


@dataclass
class CatalogReport:
    """Aggregate integrity check results without exposing raw book prose."""

    total_entries: int = 0
    commercial_allowed_count: int = 0
    blobs_verified: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


def _resolve_safe_blob(index_dir: Path, blob_name: str) -> Path | None:
    if not blob_name or "\x00" in blob_name:
        return None
    if Path(blob_name).is_absolute() or PureWindowsPath(blob_name).is_absolute():
        return None
    if blob_name.startswith(("/", "\\")):
        return None
    root = index_dir.resolve()
    candidate = (root / blob_name).resolve()
    if not candidate.is_relative_to(root):
        return None
    return candidate


def check_catalog(
    catalog_path: Path,
    index_dir: Path,
    *,
    allow_missing_blobs: bool = False,
) -> CatalogReport:
    """Validate catalog JSON structure, ISBNs, enums, licenses, and index blobs."""
    report = CatalogReport()

    if not catalog_path.is_file():
        report.errors.append(f"Catalog file not found: {catalog_path}")
        return report

    try:
        raw = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        report.errors.append(f"Failed to parse catalog JSON: {exc}")
        return report

    if isinstance(raw, list):
        entries = raw
    elif isinstance(raw, dict) and isinstance(raw.get("books"), list):
        entries = raw["books"]
    else:
        report.errors.append("Catalog JSON must be a list or an object with a 'books' list.")
        return report

    seen_isbns: set[str] = set()
    for idx, entry in enumerate(entries):
        report.total_entries += 1
        prefix = f"Entry #{idx + 1}"
        if not isinstance(entry, dict):
            report.errors.append(f"{prefix}: expected object, got {type(entry).__name__}.")
            continue

        missing = [k for k in REQUIRED_ENTRY_FIELDS if not entry.get(k)]
        if missing:
            report.errors.append(f"{prefix}: missing required field(s): {missing}.")
            continue

        try:
            isbn = validate_isbn13(str(entry["isbn13"]))
        except ValueError as exc:
            report.errors.append(f"{prefix}: {exc}")
            continue

        if isbn in seen_isbns:
            report.errors.append(f"{prefix}: duplicate ISBN-13 '{isbn}'.")
            continue
        seen_isbns.add(isbn)

        coverage_tier = str(entry["coverage_tier"])
        if coverage_tier not in COVERAGE_TIERS:
            report.errors.append(
                f"{prefix} ({isbn}): invalid coverage_tier '{coverage_tier}' "
                f"(allowed: {list(COVERAGE_TIERS)})."
            )

        source_type = str(entry["source_type"])
        if source_type not in SOURCE_TYPES:
            report.errors.append(
                f"{prefix} ({isbn}): invalid source_type '{source_type}' "
                f"(allowed: {list(SOURCE_TYPES)})."
            )

        if is_license_commercial_allowed(str(entry["license"])):
            report.commercial_allowed_count += 1

        if coverage_tier == "full_index":
            blob_name = entry.get("index_blob_path")
            if not isinstance(blob_name, str) or not blob_name.strip():
                report.errors.append(f"{prefix} ({isbn}): full_index entry requires 'index_blob_path'.")
                continue
            blob_path = _resolve_safe_blob(index_dir, blob_name)
            if blob_path is None:
                report.errors.append(
                    f"{prefix} ({isbn}): index_blob_path '{blob_name}' escapes INDEX_DIR or is absolute."
                )
                continue
            if not blob_path.is_file():
                if not allow_missing_blobs:
                    report.errors.append(
                        f"{prefix} ({isbn}): referenced index blob missing: '{blob_name}'."
                    )
                continue
            try:
                raw_json = gzip.decompress(blob_path.read_bytes()).decode("utf-8")
                payload: dict[str, Any] = json.loads(raw_json)
                validate_index_payload(payload)
                if payload["isbn13"] != isbn:
                    report.errors.append(
                        f"{prefix} ({isbn}): index blob ISBN mismatch ('{payload['isbn13']}')."
                    )
                    continue
                report.blobs_verified += 1
            except Exception as exc:
                report.errors.append(f"{prefix} ({isbn}): invalid index blob '{blob_name}': {exc}")

    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate data/catalog.json integrity and local non-consumptive index blobs.",
    )
    parser.add_argument(
        "--catalog",
        type=Path,
        default=REPO_ROOT / "data" / "catalog.json",
        help="Path to catalog JSON file (default: data/catalog.json).",
    )
    parser.add_argument(
        "--index-dir",
        type=Path,
        default=REPO_ROOT / "data" / "indexes",
        help="Directory holding .idx.json.gz blobs (default: data/indexes).",
    )
    parser.add_argument(
        "--allow-missing-blobs",
        action="store_true",
        help="Do not fail when a full_index entry's blob file is absent locally.",
    )
    args = parser.parse_args(argv)

    report = check_catalog(
        args.catalog,
        args.index_dir,
        allow_missing_blobs=args.allow_missing_blobs,
    )
    print(
        f"Catalog: {args.catalog} | entries={report.total_entries} "
        f"| commercial_allowed={report.commercial_allowed_count} "
        f"| blobs_verified={report.blobs_verified}"
    )
    if report.errors:
        for err in report.errors:
            print(f"[ERROR] {err}", file=sys.stderr)
        return 1
    print("OK: catalog integrity verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
