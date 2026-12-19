"""Unit tests for streaming PDF block extraction."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from indexer.extract import inspect_pdf, iter_pages


def _make_sample_pdf(path: Path) -> Path:
    doc = pymupdf.open()
    # Page 0: front matter with Roman label 'i'
    p0 = doc.new_page(width=612, height=792)
    p0.insert_text((72, 120), "Preface text with enough characters to count as text.")
    # Page 1: image-only / sparse page -> likely scanned
    p1 = doc.new_page(width=612, height=792)
    p1.insert_text((72, 120), "Hi")
    # Page 2: body page with Arabic label '1'
    p2 = doc.new_page(width=612, height=792)
    p2.insert_text((72, 120), "Chapter one explores algorithms and graph traversal.")
    doc.set_page_labels(
        [
            {"startpage": 0, "prefix": "", "style": "r", "firstpagenum": 1},
            {"startpage": 2, "prefix": "", "style": "D", "firstpagenum": 1},
        ]
    )
    doc.save(path)
    doc.close()
    return path


def test_iter_pages_labels_blocks_and_scanned_flag(tmp_path: Path) -> None:
    pdf_path = _make_sample_pdf(tmp_path / "sample.pdf")
    pages = list(iter_pages(pdf_path, min_chars_for_text=20))

    assert len(pages) == 3
    assert [p.page_idx for p in pages] == [0, 1, 2]
    assert [p.page_label for p in pages] == ["i", "ii", "1"]
    assert pages[0].is_likely_scanned is False
    assert pages[1].is_likely_scanned is True
    assert pages[2].is_likely_scanned is False
    assert pages[0].width == pytest.approx(612.0)
    assert pages[0].height == pytest.approx(792.0)
    assert len(pages[2].blocks) >= 1
    x0, y0, x1, y1 = pages[2].blocks[0].bbox
    assert x0 < x1 and y0 < y1
    assert "algorithms" in pages[2].blocks[0].text


def test_iter_pages_falls_back_to_one_based_labels(tmp_path: Path) -> None:
    pdf_path = tmp_path / "nolabels.pdf"
    doc = pymupdf.open()
    for i in range(2):
        page = doc.new_page()
        page.insert_text((72, 120), f"Unlabeled page number {i + 1} with body text.")
    doc.save(pdf_path)
    doc.close()

    pages = list(iter_pages(pdf_path))
    assert [p.page_label for p in pages] == ["1", "2"]


def test_inspect_pdf_summary(tmp_path: Path) -> None:
    pdf_path = _make_sample_pdf(tmp_path / "summary.pdf")
    summary = inspect_pdf(pdf_path, min_chars_for_text=20)
    assert summary.total_pages == 3
    assert summary.page_labels == ["i", "ii", "1"]
    assert summary.likely_scanned_pages == [1]


def test_iter_pages_missing_and_corrupt_files(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        list(iter_pages(tmp_path / "does_not_exist.pdf"))

    corrupt = tmp_path / "corrupt.pdf"
    corrupt.write_bytes(b"not a valid pdf payload")
    with pytest.raises(ValueError):
        list(iter_pages(corrupt))
