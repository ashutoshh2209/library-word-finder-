"""Additional edge-case tests for extraction, cleaning, and index validation."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pymupdf
import pytest

from indexer.build_index import build_index, validate_index_payload
from indexer.clean import clean_pages, clean_text
from indexer.extract import iter_pages
from indexer.normalize import normalize_text

VALID_ISBN = "9780306406157"


def _make_two_column_pdf(path: Path) -> Path:
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    # Top heading
    page.insert_text((72, 100), "Top Section Heading For Layout Test", fontsize=12)
    # Left column
    page.insert_text((72, 150), "Left column discusses binary trees and heaps.", fontsize=10)
    page.insert_text((72, 175), "Left column continues with balanced rotations.", fontsize=10)
    # Right column
    page.insert_text((320, 150), "Right column introduces hash tables and probing.", fontsize=10)
    page.insert_text((320, 175), "Right column finishes with load factor bounds.", fontsize=10)
    doc.save(path)
    doc.close()
    return path


def test_multi_column_block_extraction_captures_all_columns(tmp_path: Path) -> None:
    pdf_path = _make_two_column_pdf(tmp_path / "twocol.pdf")
    pages = list(iter_pages(pdf_path))
    assert len(pages) == 1
    texts = [b.text for b in pages[0].blocks]
    combined = " ".join(texts)
    assert "Top Section Heading" in combined
    assert "Left column discusses binary trees" in combined
    assert "Right column introduces hash tables" in combined
    # Heading block must appear before column body blocks in vertical reading order.
    heading_idx = next(i for i, t in enumerate(texts) if "Top Section Heading" in t)
    body_indices = [i for i, t in enumerate(texts) if "column" in t]
    assert all(heading_idx < bi for bi in body_indices)


def test_alternating_odd_even_headers_with_varying_page_numbers(tmp_path: Path) -> None:
    doc = pymupdf.open()
    for i in range(6):
        page = doc.new_page(width=612, height=792)
        if i % 2 == 0:
            page.insert_text((72, 40), f"{i + 1}  Foundations of Databases", fontsize=10)
        else:
            page.insert_text((72, 40), f"Chapter 3: Transactions  {i + 1}", fontsize=10)
        page.insert_text((72, 200), f"Body content number {i} studies locking protocols.", fontsize=11)
        page.insert_text((300, 760), f"- {i + 1} -", fontsize=10)
    pdf_path = tmp_path / "alt_numbered.pdf"
    doc.save(pdf_path)
    doc.close()

    cleaned = list(clean_pages(pdf_path))
    assert len(cleaned) == 6
    for cp in cleaned:
        assert cp.stripped_header_count == 1
        assert cp.stripped_footer_count == 1
        assert "foundations of databases" not in cp.body_text.lower()
        assert "transactions" not in cp.body_text.lower()
        assert "locking protocols" in cp.body_text.lower()


def test_roman_front_matter_and_restarted_chapter_page_labels(tmp_path: Path) -> None:
    doc = pymupdf.open()
    for i in range(7):
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 180), f"Section body text index {i} with sufficient length.", fontsize=11)
    # Roman front matter (0-1), body starting at 1 (2-4), restarted appendix starting at 1 (5-6)
    doc.set_page_labels(
        [
            {"startpage": 0, "prefix": "", "style": "r", "firstpagenum": 1},
            {"startpage": 2, "prefix": "", "style": "D", "firstpagenum": 1},
            {"startpage": 5, "prefix": "A-", "style": "D", "firstpagenum": 1},
        ]
    )
    pdf_path = tmp_path / "restarted.pdf"
    doc.save(pdf_path)
    doc.close()

    payload = build_index(pdf_path, isbn13=VALID_ISBN)
    validate_index_payload(payload)
    assert payload["page_labels"] == ["i", "ii", "1", "2", "3", "A-1", "A-2"]


def test_ligature_and_hyphen_pipeline_preserves_inline_compound_before_split() -> None:
    raw = "An ef\ufb01cient multi-\nthreaded \ufb02ow in an o\ufb03ce uses client-server RPC."
    cleaned = clean_text(raw)
    assert "efficient" in cleaned
    assert "multithreaded" in cleaned
    assert "flow" in cleaned
    assert "office" in cleaned
    assert "client-server" in cleaned

    tokens = normalize_text(cleaned)
    assert "effici" in tokens
    assert "multithread" in tokens
    assert "flow" in tokens
    assert "offic" in tokens
    assert "client" in tokens and "server" in tokens


def test_build_index_contains_no_prose_or_positions(tmp_path: Path) -> None:
    sentinel_sentence = "Secretive elephants traverse quiet canyons under twilight skies."
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 180), sentinel_sentence, fontsize=11)
    pdf_path = tmp_path / "prose_check.pdf"
    doc.save(pdf_path)
    doc.close()

    payload = build_index(pdf_path, isbn13=VALID_ISBN)
    validate_index_payload(payload)
    serialized = json.dumps(payload)
    assert sentinel_sentence not in serialized
    assert "elephants traverse" not in serialized
    for postings in payload["terms"].values():
        assert all(
            isinstance(pair, list)
            and len(pair) == 2
            and all(type(x) is int for x in pair)
            for pair in postings
        )


def test_validate_index_payload_rejects_malformed_and_truncated_structures(tmp_path: Path) -> None:
    doc = pymupdf.open()
    p0 = doc.new_page(width=612, height=792)
    p0.insert_text((72, 180), "Algorithms and graphs appear throughout computer science.", fontsize=11)
    p1 = doc.new_page(width=612, height=792)
    p1.insert_text((72, 180), "Algorithms optimize memory usage across graph traversals.", fontsize=11)
    pdf_path = tmp_path / "valid.pdf"
    doc.save(pdf_path)
    doc.close()

    valid = build_index(pdf_path, isbn13=VALID_ISBN)

    # Missing required key (truncated payload)
    missing = deepcopy(valid)
    del missing["terms"]
    with pytest.raises(ValueError, match="missing keys"):
        validate_index_payload(missing)

    # Boolean disguised as int (Python bool is subclass of int)
    bool_count = deepcopy(valid)
    bool_count["terms"]["algorithm"][0] = [0, True]
    with pytest.raises(ValueError, match="integers only"):
        validate_index_payload(bool_count)

    # Negative page_token_counts
    neg_tokens = deepcopy(valid)
    neg_tokens["page_token_counts"][0] = -5
    with pytest.raises(ValueError, match="non-negative integers"):
        validate_index_payload(neg_tokens)

    # Unsorted / duplicate page_idx postings
    unsorted = deepcopy(valid)
    unsorted["terms"]["algorithm"] = [[1, 1], [0, 1]]
    with pytest.raises(ValueError, match="strictly ascending"):
        validate_index_payload(unsorted)

    dup_idx = deepcopy(valid)
    dup_idx["terms"]["algorithm"] = [[0, 1], [0, 2]]
    with pytest.raises(ValueError, match="strictly ascending"):
        validate_index_payload(dup_idx)

    # Empty posting list
    empty_postings = deepcopy(valid)
    empty_postings["terms"]["algorithm"] = []
    with pytest.raises(ValueError, match="non-empty list"):
        validate_index_payload(empty_postings)

    # Non-dict payload
    with pytest.raises(ValueError, match="JSON object"):
        validate_index_payload(["not", "a", "dict"])  # type: ignore[arg-type]
