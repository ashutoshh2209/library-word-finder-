"""Unit tests for two-pass header/footer stripping and text cleanup."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from indexer.clean import (
    clean_pages,
    clean_text,
    is_bare_page_number,
    normalize_band_signature,
)


def _create_pdf(path: Path, pages: list[list[tuple[float, float, str]]]) -> Path:
    doc = pymupdf.open()
    for items in pages:
        page = doc.new_page(width=612, height=792)
        for x, y, text in items:
            page.insert_text((x, y), text, fontsize=11)
    doc.save(path)
    doc.close()
    return path


def test_clean_text_ligatures_and_hyphens() -> None:
    raw = "An ef\ufb01cient multi-\nthreaded   \ufb02ow uses read-only\n\n\n\ncache."
    cleaned = clean_text(raw)
    assert "efficient" in cleaned
    assert "flow" in cleaned
    assert "multithreaded" in cleaned
    assert "read-only" in cleaned
    assert "   " not in cleaned
    assert "\n\n\n" not in cleaned


def test_clean_text_line_end_hyphen_with_spaces() -> None:
    assert clean_text("auto- \n  matic") == "automatic"


def test_normalize_band_signature_ignores_numbers() -> None:
    assert normalize_band_signature("Chapter 4  12") == normalize_band_signature("Chapter 4  14")
    assert normalize_band_signature("Memory Systems  99") == "memory systems"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("12", True),
        ("- 42 -", True),
        ("iv", True),
        ("XII", True),
        ("[vii]", True),
        ("Chapter 4", False),
        ("Memory", False),
        ("", False),
    ],
)
def test_is_bare_page_number(text: str, expected: bool) -> None:
    assert is_bare_page_number(text) is expected


def test_repeating_headers_with_varying_numbers_stripped_body_preserved(tmp_path: Path) -> None:
    pages = [
        [
            (72, 40, f"Chapter 4: Memory {10 + i}"),
            (72, 200, f"Unique body discussion number {i} on virtual pages."),
            (300, 760, str(10 + i)),
        ]
        for i in range(4)
    ]
    # Include the word "memory" in the body of page 2 only.
    pages[2].append((72, 240, "Physical memory allocation occurs in frames."))
    pdf_path = _create_pdf(tmp_path / "headers.pdf", pages)

    cleaned = list(clean_pages(pdf_path))
    assert len(cleaned) == 4
    for idx, cp in enumerate(cleaned):
        assert cp.stripped_header_count == 1
        assert cp.stripped_footer_count == 1
        assert "chapter 4" not in cp.body_text.lower()
        if idx == 2:
            assert "physical memory allocation" in cp.body_text.lower()
        else:
            assert "memory" not in cp.body_text.lower()


def test_alternating_odd_even_running_headers_stripped(tmp_path: Path) -> None:
    pages = []
    for i in range(6):
        header = "Author Name" if i % 2 == 0 else "Book Title"
        footer = "iv" if i == 0 else ("xii" if i == 1 else f"- {i + 1} -")
        pages.append(
            [
                (72, 40, header),
                (72, 200, f"Section {i} body discusses graphs and trees."),
                (300, 760, footer),
            ]
        )
    pdf_path = _create_pdf(tmp_path / "alternating.pdf", pages)

    cleaned = list(clean_pages(pdf_path))
    assert len(cleaned) == 6
    for cp in cleaned:
        assert cp.stripped_header_count == 1
        assert cp.stripped_footer_count == 1
        assert "author name" not in cp.body_text.lower()
        assert "book title" not in cp.body_text.lower()
        assert "graphs and trees" in cp.body_text.lower()


def test_content_hash_ignores_stripped_header_and_tracks_body(tmp_path: Path) -> None:
    def _build(path: Path, header_prefix: str, body_override: dict[int, str] | None = None) -> Path:
        body_override = body_override or {}
        pages = [
            [
                (72, 40, f"{header_prefix} {i + 1}"),
                (72, 200, body_override.get(i, "Identical body text across both editions.")),
                (300, 760, str(i + 1)),
            ]
            for i in range(3)
        ]
        return _create_pdf(path, pages)

    pdf_a = _build(tmp_path / "a.pdf", "Running Header Alpha")
    pdf_b = _build(tmp_path / "b.pdf", "Different Running Header Beta")
    pdf_c = _build(
        tmp_path / "c.pdf",
        "Running Header Alpha",
        body_override={1: "Modified body text on page two."},
    )

    cleaned_a = list(clean_pages(pdf_a))
    cleaned_b = list(clean_pages(pdf_b))
    cleaned_c = list(clean_pages(pdf_c))

    assert [p.content_hash for p in cleaned_a] == [p.content_hash for p in cleaned_b]
    assert len(cleaned_a[0].content_hash) == 16
    assert cleaned_a[0].content_hash == cleaned_c[0].content_hash
    assert cleaned_a[1].content_hash != cleaned_c[1].content_hash
