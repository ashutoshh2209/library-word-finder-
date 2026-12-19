"""Non-consumptive .idx.json builder, validator, and deterministic gzip writer."""

from __future__ import annotations

import gzip
import json
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from indexer.clean import clean_pages
from indexer.normalize import NORMALIZER_VERSION, normalize_text

SCHEMA_VERSION = "1.0"
OCR_VERSION = "none"

ALLOWED_TOP_LEVEL_KEYS: frozenset[str] = frozenset(
    {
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
)


@dataclass(frozen=True)
class IndexStats:
    """Benchmark metrics returned after scanning a PDF into an index file."""

    raw_pdf_bytes: int
    uncompressed_json_bytes: int
    gzipped_bytes: int
    compression_ratio: float
    total_pages: int
    unique_terms: int
    total_tokens: int
    likely_scanned_pages: int
    elapsed_seconds: float
    output_path: Path


def _is_strict_int(value: Any) -> bool:
    """Return True if value is an int and not a bool."""
    return isinstance(value, int) and not isinstance(value, bool)


def validate_isbn13(isbn: str) -> str:
    """Strip hyphens/spaces and validate a 13-digit ISBN-13 check digit.

    Raises:
        ValueError: If the cleaned value is not 13 digits or fails checksum.
    """
    cleaned = isbn.replace("-", "").replace(" ", "").strip()
    if len(cleaned) != 13 or not cleaned.isdigit():
        raise ValueError(
            f"Invalid ISBN-13 '{isbn}': expected exactly 13 digits after removing hyphens/spaces."
        )
    total = sum(int(ch) * (1 if idx % 2 == 0 else 3) for idx, ch in enumerate(cleaned[:12]))
    expected_check = (10 - (total % 10)) % 10
    actual_check = int(cleaned[12])
    if actual_check != expected_check:
        raise ValueError(
            f"Invalid ISBN-13 check digit for '{isbn}': expected {expected_check}, got {actual_check}."
        )
    return cleaned


def _serialize_index_json(payload: dict[str, Any]) -> bytes:
    """Serialize validated index payload to compact, deterministic UTF-8 JSON."""
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def validate_index_payload(payload: dict[str, Any]) -> None:
    """Assert payload strictly conforms to docs/INDEX_CONTRACT.md (non-consumptive).

    Raises:
        ValueError: If any key, type, length, or posting entry violates the contract.
    """
    if not isinstance(payload, dict):
        raise ValueError("Index payload must be a JSON object.")

    keys = set(payload.keys())
    if keys != ALLOWED_TOP_LEVEL_KEYS:
        missing = sorted(ALLOWED_TOP_LEVEL_KEYS - keys)
        extra = sorted(keys - ALLOWED_TOP_LEVEL_KEYS)
        parts: list[str] = []
        if missing:
            parts.append(f"missing keys {missing}")
        if extra:
            parts.append(f"unexpected keys {extra}")
        raise ValueError(f"Index payload schema mismatch: {', '.join(parts)}.")

    for str_key in (
        "schema_version",
        "normalizer_version",
        "ocr_version",
        "isbn13",
        "source_type",
        "license",
    ):
        if not isinstance(payload[str_key], str) or not payload[str_key]:
            raise ValueError(f"Field '{str_key}' must be a non-empty string.")

    total_pages = payload["total_pages"]
    if not _is_strict_int(total_pages) or total_pages < 0:
        raise ValueError("Field 'total_pages' must be a non-negative integer.")

    page_labels = payload["page_labels"]
    if not isinstance(page_labels, list) or len(page_labels) != total_pages:
        raise ValueError("Field 'page_labels' must be a list of length total_pages.")
    if not all(isinstance(lbl, str) for lbl in page_labels):
        raise ValueError("All entries in 'page_labels' must be strings.")

    page_hashes = payload["page_hashes"]
    if not isinstance(page_hashes, list) or len(page_hashes) != total_pages:
        raise ValueError("Field 'page_hashes' must be a list of length total_pages.")
    if not all(isinstance(h, str) and len(h) > 0 for h in page_hashes):
        raise ValueError("All entries in 'page_hashes' must be non-empty strings.")

    page_token_counts = payload["page_token_counts"]
    if not isinstance(page_token_counts, list) or len(page_token_counts) != total_pages:
        raise ValueError("Field 'page_token_counts' must be a list of length total_pages.")
    if not all(_is_strict_int(c) and c >= 0 for c in page_token_counts):
        raise ValueError("All entries in 'page_token_counts' must be non-negative integers.")

    terms = payload["terms"]
    if not isinstance(terms, dict):
        raise ValueError("Field 'terms' must be a dictionary mapping term -> posting list.")

    for term, postings in terms.items():
        if not isinstance(term, str) or not term:
            raise ValueError("All keys in 'terms' must be non-empty strings.")
        if not isinstance(postings, list) or not postings:
            raise ValueError(f"Posting list for term '{term}' must be a non-empty list.")
        prev_page_idx = -1
        for entry in postings:
            if not isinstance(entry, list) or len(entry) != 2:
                raise ValueError(
                    f"Posting entry for term '{term}' must be a 2-element [page_idx, count] list."
                )
            page_idx, count = entry
            if not _is_strict_int(page_idx) or not _is_strict_int(count):
                raise ValueError(
                    f"Posting entry for term '{term}' must contain integers only (got {entry!r})."
                )
            if page_idx < 0 or page_idx >= total_pages:
                raise ValueError(
                    f"Posting page_idx {page_idx} for term '{term}' out of range [0, {total_pages})."
                )
            if count < 1:
                raise ValueError(
                    f"Posting count for term '{term}' on page {page_idx} must be >= 1."
                )
            if page_idx <= prev_page_idx:
                raise ValueError(
                    f"Posting list for term '{term}' must be strictly ascending by page_idx."
                )
            prev_page_idx = page_idx


def _build_index_internal(
    pdf_path: Path,
    isbn13: str,
    source_type: str = "open_access",
    license_name: str = "CC-BY-4.0",
    min_chars_for_text: int = 20,
    skip_isbn_check: bool = False,
) -> tuple[dict[str, Any], int]:
    """Build contract payload and also return count of likely-scanned pages."""
    if skip_isbn_check:
        normalized_isbn = isbn13.replace("-", "").replace(" ", "").strip()
        if not normalized_isbn:
            raise ValueError("ISBN-13 cannot be empty.")
    else:
        normalized_isbn = validate_isbn13(isbn13)

    page_labels: list[str] = []
    page_hashes: list[str] = []
    page_token_counts: list[int] = []
    postings_by_term: dict[str, list[list[int]]] = defaultdict(list)
    likely_scanned_pages = 0

    for cleaned in clean_pages(Path(pdf_path), min_chars_for_text=min_chars_for_text):
        page_labels.append(cleaned.page_label)
        page_hashes.append(cleaned.content_hash)
        if cleaned.is_likely_scanned:
            likely_scanned_pages += 1

        tokens = normalize_text(cleaned.body_text)
        page_token_counts.append(len(tokens))

        counts = Counter(tokens)
        for term, count in counts.items():
            postings_by_term[term].append([cleaned.page_idx, count])

    sorted_terms: dict[str, list[list[int]]] = {
        term: sorted(postings_by_term[term], key=lambda item: item[0])
        for term in sorted(postings_by_term.keys())
    }

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "normalizer_version": NORMALIZER_VERSION,
        "ocr_version": OCR_VERSION,
        "isbn13": normalized_isbn,
        "source_type": source_type,
        "license": license_name,
        "total_pages": len(page_labels),
        "page_labels": page_labels,
        "page_hashes": page_hashes,
        "page_token_counts": page_token_counts,
        "terms": sorted_terms,
    }
    validate_index_payload(payload)
    return payload, likely_scanned_pages


def build_index(
    pdf_path: Path,
    isbn13: str,
    source_type: str = "open_access",
    license_name: str = "CC-BY-4.0",
    min_chars_for_text: int = 20,
    skip_isbn_check: bool = False,
) -> dict[str, Any]:
    """Build and validate a non-consumptive .idx.json payload from a PDF."""
    payload, _ = _build_index_internal(
        pdf_path=pdf_path,
        isbn13=isbn13,
        source_type=source_type,
        license_name=license_name,
        min_chars_for_text=min_chars_for_text,
        skip_isbn_check=skip_isbn_check,
    )
    return payload


def write_index_gz(payload: dict[str, Any], output_path: Path) -> int:
    """Validate payload, write deterministic gzipped JSON, and return byte size."""
    validate_index_payload(payload)
    raw_json = _serialize_index_json(payload)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("wb") as raw_fh:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw_fh, mtime=0) as gz_fh:
            gz_fh.write(raw_json)
    return out.stat().st_size


def scan_pdf_to_index(
    pdf_path: Path,
    isbn13: str,
    output_dir: Path,
    source_type: str = "open_access",
    license_name: str = "CC-BY-4.0",
    min_chars_for_text: int = 20,
    skip_isbn_check: bool = False,
) -> IndexStats:
    """Scan a PDF into ``{output_dir}/{isbn13}.idx.json.gz`` and return benchmarks."""
    start = time.perf_counter()
    pdf = Path(pdf_path)
    raw_pdf_bytes = pdf.stat().st_size if pdf.is_file() else 0

    payload, likely_scanned_pages = _build_index_internal(
        pdf_path=pdf,
        isbn13=isbn13,
        source_type=source_type,
        license_name=license_name,
        min_chars_for_text=min_chars_for_text,
        skip_isbn_check=skip_isbn_check,
    )
    raw_json = _serialize_index_json(payload)
    uncompressed_json_bytes = len(raw_json)

    output_path = Path(output_dir) / f"{payload['isbn13']}.idx.json.gz"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as raw_fh:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw_fh, mtime=0) as gz_fh:
            gz_fh.write(raw_json)
    gzipped_bytes = output_path.stat().st_size

    elapsed = time.perf_counter() - start
    compression_ratio = (
        uncompressed_json_bytes / gzipped_bytes if gzipped_bytes > 0 else 0.0
    )

    return IndexStats(
        raw_pdf_bytes=raw_pdf_bytes,
        uncompressed_json_bytes=uncompressed_json_bytes,
        gzipped_bytes=gzipped_bytes,
        compression_ratio=compression_ratio,
        total_pages=payload["total_pages"],
        unique_terms=len(payload["terms"]),
        total_tokens=sum(payload["page_token_counts"]),
        likely_scanned_pages=likely_scanned_pages,
        elapsed_seconds=elapsed,
        output_path=output_path,
    )
