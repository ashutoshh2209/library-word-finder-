"""Adapter converting HathiTrust Extracted Features-style JSON-LD into .idx.json.

Only ``body.tokenPosCount`` is aggregated; running ``header`` and ``footer``
sections are intentionally ignored to keep noise out of term frequencies.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from indexer.build_index import SCHEMA_VERSION, validate_index_payload, validate_isbn13
from indexer.normalize import NORMALIZER_VERSION, normalize_text


def _page_hash_from_counts(counts: Counter[str]) -> str:
    """Compute a deterministic 16-hex SHA-256 from sorted term:count pairs."""
    digest_input = ",".join(f"{term}:{counts[term]}" for term in sorted(counts.keys()))
    return hashlib.sha256(digest_input.encode("utf-8")).hexdigest()[:16]


def convert_htrc_ef(
    ef_payload: dict[str, Any],
    isbn13: str,
    *,
    license_name: str = "CC-BY-4.0",
    ocr_version: str = "htrc_ef",
    skip_isbn_check: bool = False,
) -> dict[str, Any]:
    """Convert an HTRC Extracted Features-style dict into a validated .idx.json payload."""
    if skip_isbn_check:
        normalized_isbn = isbn13.replace("-", "").replace(" ", "").strip()
        if not normalized_isbn:
            raise ValueError("ISBN-13 cannot be empty.")
    else:
        normalized_isbn = validate_isbn13(isbn13)

    features = ef_payload.get("features")
    if not isinstance(features, dict) or not isinstance(features.get("pages"), list):
        raise ValueError("HTRC EF payload must contain 'features.pages' as a list.")

    pages: list[dict[str, Any]] = features["pages"]
    page_labels: list[str] = []
    page_hashes: list[str] = []
    page_token_counts: list[int] = []
    postings_by_term: dict[str, list[list[int]]] = defaultdict(list)

    for page_idx, page in enumerate(pages):
        if not isinstance(page, dict):
            raise ValueError(f"HTRC EF page at index {page_idx} must be an object.")
        seq_label = str(page.get("seq") or f"{page_idx + 1}").strip()
        page_labels.append(seq_label)

        body = page.get("body")
        token_pos_count = body.get("tokenPosCount", {}) if isinstance(body, dict) else {}
        if not isinstance(token_pos_count, dict):
            raise ValueError(f"HTRC EF page {page_idx} body.tokenPosCount must be an object.")

        counts: Counter[str] = Counter()
        for raw_token, pos_map in token_pos_count.items():
            if not isinstance(raw_token, str) or not isinstance(pos_map, dict):
                continue
            raw_count = sum(
                int(c) for c in pos_map.values() if isinstance(c, int) and not isinstance(c, bool) and c > 0
            )
            if raw_count <= 0:
                continue
            for norm_token in normalize_text(raw_token):
                counts[norm_token] += raw_count

        page_token_counts.append(sum(counts.values()))
        page_hashes.append(_page_hash_from_counts(counts))
        for term, count in counts.items():
            postings_by_term[term].append([page_idx, count])

    sorted_terms = {
        term: sorted(postings_by_term[term], key=lambda pair: pair[0])
        for term in sorted(postings_by_term.keys())
    }

    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "normalizer_version": NORMALIZER_VERSION,
        "ocr_version": ocr_version,
        "isbn13": normalized_isbn,
        "source_type": "htrc_ef",
        "license": license_name,
        "total_pages": len(page_labels),
        "page_labels": page_labels,
        "page_hashes": page_hashes,
        "page_token_counts": page_token_counts,
        "terms": sorted_terms,
    }
    validate_index_payload(payload)
    return payload


def convert_htrc_ef_file(
    input_path: Path,
    isbn13: str,
    *,
    license_name: str = "CC-BY-4.0",
    ocr_version: str = "htrc_ef",
    skip_isbn_check: bool = False,
) -> dict[str, Any]:
    """Load an HTRC EF JSON-LD file from disk and convert it to .idx.json."""
    raw = json.loads(Path(input_path).read_text(encoding="utf-8"))
    return convert_htrc_ef(
        raw,
        isbn13=isbn13,
        license_name=license_name,
        ocr_version=ocr_version,
        skip_isbn_check=skip_isbn_check,
    )
