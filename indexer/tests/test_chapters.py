"""Tests for embedded PDF outline (TOC) extraction."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pymupdf

from indexer.chapters import extract_chapters

REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_book_with_toc(path: Path) -> Path:
    doc = pymupdf.open()
    for i in range(6):
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 180), f"Synthetic body text on page index {i}.", fontsize=11)
    doc.set_page_labels(
        [
            {"startpage": 0, "prefix": "", "style": "r", "firstpagenum": 1},
            {"startpage": 1, "prefix": "", "style": "D", "firstpagenum": 1},
        ]
    )
    doc.set_toc(
        [
            [1, "Preface", 1],
            [1, "Chapter 1: Foundations", 2],
            [2, "1.1 Ignored Subsection", 3],
            [1, "Chapter 2: Graphs", 4],
            [1, "Chapter 3: Summary", 6],
        ]
    )
    doc.save(path)
    doc.close()
    return path


def test_extract_chapters_with_roman_labels_and_nested_toc(tmp_path: Path) -> None:
    pdf = _make_book_with_toc(tmp_path / "toc.pdf")
    chapters = extract_chapters(pdf)

    assert len(chapters) == 4
    assert [c.title for c in chapters] == [
        "Preface",
        "Chapter 1: Foundations",
        "Chapter 2: Graphs",
        "Chapter 3: Summary",
    ]
    assert (chapters[0].start_idx, chapters[0].end_idx) == (0, 0)
    assert (chapters[0].start_label, chapters[0].end_label) == ("i", "i")
    assert (chapters[1].start_idx, chapters[1].end_idx) == (1, 2)
    assert (chapters[1].start_label, chapters[1].end_label) == ("1", "2")
    assert (chapters[2].start_idx, chapters[2].end_idx) == (3, 4)
    assert (chapters[2].start_label, chapters[2].end_label) == ("3", "4")
    assert (chapters[3].start_idx, chapters[3].end_idx) == (5, 5)
    assert (chapters[3].start_label, chapters[3].end_label) == ("5", "5")


def test_extract_chapters_empty_when_no_bookmarks(tmp_path: Path) -> None:
    pdf = tmp_path / "no_toc.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 180), "Book without embedded outline metadata.", fontsize=11)
    doc.save(pdf)
    doc.close()

    assert extract_chapters(pdf) == []


def test_cli_inspect_include_toc_text_and_json(tmp_path: Path) -> None:
    pdf = _make_book_with_toc(tmp_path / "cli_toc.pdf")

    txt = subprocess.run(
        [sys.executable, "-m", "indexer", "inspect", str(pdf), "--include-toc"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert txt.returncode == 0, txt.stderr
    assert "Chapters:" in txt.stdout
    assert "Chapter 2: Graphs (pp. 3-4, idx 3-4)" in txt.stdout
    assert "Synthetic body text" not in txt.stdout

    js = subprocess.run(
        [sys.executable, "-m", "indexer", "inspect", str(pdf), "--include-toc", "--json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert js.returncode == 0, js.stderr
    data = json.loads(js.stdout)
    assert len(data["chapters"]) == 4
    assert data["chapters"][2]["title"] == "Chapter 2: Graphs"
