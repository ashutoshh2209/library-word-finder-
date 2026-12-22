"""Unit tests for the HathiTrust Extracted Features-style adapter."""

from __future__ import annotations

from pathlib import Path

import pytest

from indexer.adapters.htrc_ef import convert_htrc_ef, convert_htrc_ef_file
from indexer.build_index import validate_index_payload
from indexer.normalize import NORMALIZER_VERSION

FIXTURE = Path(__file__).parent / "fixtures" / "sample_htrc_ef.json"
VALID_ISBN = "9780306406157"


def test_convert_htrc_ef_ignores_headers_footers_and_merges_stems() -> None:
    payload = convert_htrc_ef_file(FIXTURE, isbn13=VALID_ISBN, license_name="CC-BY-4.0")
    validate_index_payload(payload)

    assert payload["source_type"] == "htrc_ef"
    assert payload["normalizer_version"] == NORMALIZER_VERSION
    assert payload["total_pages"] == 2
    assert payload["page_labels"] == ["00000001", "00000002"]

    # Header and footer tokens must be excluded completely.
    assert "headeronli" not in payload["terms"]
    assert "footeronli" not in payload["terms"]
    assert "the" not in payload["terms"]

    # Page 0 header had "memory": 2, body had 0 -> only page 1 (count=4) should match!
    assert payload["terms"]["memori"] == [[1, 4]]
    # "Algorithms" (2) + "algorithm" (1) merged to "algorithm": 3 on page 0.
    assert payload["terms"]["algorithm"] == [[0, 3]]
    assert payload["terms"]["graph"] == [[0, 2]]
    # Protected token + Snowball variant merging on page 1.
    assert payload["terms"]["c++"] == [[1, 2]]
    assert payload["terms"]["optim"] == [[1, 3]]
    assert payload["page_token_counts"] == [5, 9]


def test_convert_htrc_ef_rejects_missing_pages() -> None:
    with pytest.raises(ValueError, match="features.pages"):
        convert_htrc_ef({"features": {}}, isbn13=VALID_ISBN)
