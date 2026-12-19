"""End-to-end tests for index building, validation, gzip output, and CLI."""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pymupdf
import pytest

from indexer.build_index import (
    build_index,
    scan_pdf_to_index,
    validate_index_payload,
    validate_isbn13,
    write_index_gz,
)
from indexer.normalize import normalize_query

VALID_ISBN_HYPHENATED = "978-0-13-110362-7"
VALID_ISBN_CLEAN = "9780131103627"
INVALID_ISBN = "978-0-13-110362-0"


def _make_book_pdf(path: Path) -> Path:
    """Create a 5-page synthetic PDF with Roman front matter, repeating header, and body."""
    doc = pymupdf.open()
    bodies = [
        "Preface introducing foundational concepts for readers.",
        "Table of contents covering scheduling and paging topics.",
        "Paging allows efficient memory reuse across running tasks.",
        "Virtual tables map logical addresses cleanly using caches.",
        "Multi-\nthreaded engines coordinate memory and lock queues.",
    ]
    for idx, body in enumerate(bodies):
        page = doc.new_page(width=612, height=792)
        # Repeating header containing "Memory" on every page.
        page.insert_text((72, 40), "Chapter 4: Memory", fontsize=11)
        page.insert_text((72, 180), body, fontsize=11)
        # Bare footer page number.
        footer_text = "i" if idx == 0 else ("ii" if idx == 1 else str(idx - 1))
        page.insert_text((300, 760), footer_text, fontsize=11)

    doc.set_page_labels(
        [
            {"startpage": 0, "prefix": "", "style": "r", "firstpagenum": 1},
            {"startpage": 2, "prefix": "", "style": "D", "firstpagenum": 1},
        ]
    )
    doc.save(path)
    doc.close()
    return path


def test_validate_isbn13() -> None:
    assert validate_isbn13(VALID_ISBN_HYPHENATED) == VALID_ISBN_CLEAN
    assert validate_isbn13("978 0 13 110362 7") == VALID_ISBN_CLEAN
    with pytest.raises(ValueError, match="check digit"):
        validate_isbn13(INVALID_ISBN)
    with pytest.raises(ValueError, match="13 digits"):
        validate_isbn13("978-123")


def test_end_to_end_build_index_strips_header_and_maps_labels(tmp_path: Path) -> None:
    pdf_path = _make_book_pdf(tmp_path / "book.pdf")
    payload = build_index(pdf_path, isbn13=VALID_ISBN_HYPHENATED)

    validate_index_payload(payload)
    assert payload["schema_version"] == "1.0"
    assert payload["ocr_version"] == "none"
    assert payload["isbn13"] == VALID_ISBN_CLEAN
    assert payload["total_pages"] == 5
    assert payload["page_labels"] == ["i", "ii", "1", "2", "3"]
    assert len(payload["page_hashes"]) == 5
    assert len(payload["page_token_counts"]) == 5

    # Keys sorted alphabetically.
    assert list(payload["terms"].keys()) == sorted(payload["terms"].keys())

    # "memory" appeared in header on ALL 5 pages, but in body ONLY on pages 2 and 4.
    [mem_stem] = normalize_query("memory")
    assert payload["terms"][mem_stem] == [[2, 1], [4, 1]]

    # Line-end hyphen "Multi-\nthreaded" joined to "multithreaded".
    [mt_stem] = normalize_query("multithreaded")
    assert payload["terms"][mt_stem] == [[4, 1]]


def test_validate_index_payload_rejects_violations(tmp_path: Path) -> None:
    pdf_path = _make_book_pdf(tmp_path / "valid.pdf")
    base = build_index(pdf_path, isbn13=VALID_ISBN_CLEAN)

    extra_key = deepcopy(base)
    extra_key["snippet"] = "should never be stored"
    with pytest.raises(ValueError, match="unexpected keys"):
        validate_index_payload(extra_key)

    bad_posting_len = deepcopy(base)
    first_term = next(iter(bad_posting_len["terms"]))
    bad_posting_len["terms"][first_term][0] = [0, 1, 99]
    with pytest.raises(ValueError, match="2-element"):
        validate_index_payload(bad_posting_len)

    bad_posting_type = deepcopy(base)
    bad_posting_type["terms"][first_term][0] = [0, "one"]
    with pytest.raises(ValueError, match="integers only"):
        validate_index_payload(bad_posting_type)

    bad_page_idx = deepcopy(base)
    bad_page_idx["terms"][first_term][0] = [99, 1]
    with pytest.raises(ValueError, match="out of range"):
        validate_index_payload(bad_page_idx)

    bad_counts_len = deepcopy(base)
    bad_counts_len["page_token_counts"].pop()
    with pytest.raises(ValueError, match="length total_pages"):
        validate_index_payload(bad_counts_len)


def test_deterministic_gzip_output(tmp_path: Path) -> None:
    pdf_path = _make_book_pdf(tmp_path / "det.pdf")
    payload = build_index(pdf_path, isbn13=VALID_ISBN_CLEAN)
    out1 = tmp_path / "out1" / "index.idx.json.gz"
    out2 = tmp_path / "out2" / "index.idx.json.gz"

    size1 = write_index_gz(payload, out1)
    size2 = write_index_gz(payload, out2)

    assert size1 == size2
    assert out1.read_bytes() == out2.read_bytes()

    roundtrip = json.loads(gzip.decompress(out1.read_bytes()).decode("utf-8"))
    assert roundtrip == payload


def test_scan_pdf_to_index_stats(tmp_path: Path) -> None:
    pdf_path = _make_book_pdf(tmp_path / "stats.pdf")
    stats = scan_pdf_to_index(pdf_path, isbn13=VALID_ISBN_CLEAN, output_dir=tmp_path / "idx")
    assert stats.output_path == tmp_path / "idx" / f"{VALID_ISBN_CLEAN}.idx.json.gz"
    assert stats.output_path.is_file()
    assert stats.total_pages == 5
    assert stats.unique_terms > 0
    assert stats.total_tokens > 0
    assert stats.raw_pdf_bytes > 0
    assert stats.uncompressed_json_bytes > 0
    assert stats.gzipped_bytes > 0
    assert stats.compression_ratio > 0
    assert stats.elapsed_seconds >= 0


def test_cli_inspect_and_scan(tmp_path: Path) -> None:
    pdf_path = _make_book_pdf(tmp_path / "cli.pdf")
    out_dir = tmp_path / "out"
    repo_root = Path(__file__).resolve().parents[2]

    inspect_proc = subprocess.run(
        [sys.executable, "-m", "indexer", "inspect", str(pdf_path)],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    assert inspect_proc.returncode == 0, inspect_proc.stderr
    assert "Pages: 5" in inspect_proc.stdout
    assert "i, ii, 1, 2, 3" in inspect_proc.stdout
    # Must never dump raw book body text.
    assert "Preface introducing" not in inspect_proc.stdout

    scan_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "indexer",
            "scan",
            str(pdf_path),
            "--isbn",
            VALID_ISBN_HYPHENATED,
            "--out",
            str(out_dir),
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    assert scan_proc.returncode == 0, scan_proc.stderr
    out_file = out_dir / f"{VALID_ISBN_CLEAN}.idx.json.gz"
    assert out_file.is_file()
    assert "Preface introducing" not in scan_proc.stdout

    bad_isbn_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "indexer",
            "scan",
            str(pdf_path),
            "--isbn",
            INVALID_ISBN,
            "--out",
            str(out_dir),
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    assert bad_isbn_proc.returncode != 0
    assert "check digit" in bad_isbn_proc.stderr.lower()
