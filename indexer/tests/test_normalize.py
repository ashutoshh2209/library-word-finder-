"""Parametrized unit tests for text and query normalization."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from indexer.normalize import NORMALIZER_VERSION, normalize_query, normalize_text

VECTORS_PATH = Path(__file__).resolve().parents[2] / "shared" / "norm_test_cases.json"
VECTORS = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


def test_normalizer_version_constant() -> None:
    assert NORMALIZER_VERSION == "1.0.0"


def test_vector_count_in_expected_range() -> None:
    assert 15 <= len(VECTORS) <= 20


@pytest.mark.parametrize("case", VECTORS, ids=[c["note"] for c in VECTORS])
def test_shared_norm_vectors(case: dict) -> None:
    actual = normalize_text(case["input"])
    assert actual == case["expected_tokens"], f"Failed vector: {case['note']}"


@pytest.mark.parametrize("query", ["C++", "TCP/IP", "Optimizing Graphs", "Dijkstra's algorithm"])
def test_normalize_query_matches_normalize_text(query: str) -> None:
    assert normalize_query(query) == normalize_text(query)


def test_drop_pure_digits_flag() -> None:
    assert normalize_text("HTTP 404 error") == ["http", "error"]
    assert normalize_text("HTTP 404 error", drop_pure_digits=False) == ["http", "404", "error"]
