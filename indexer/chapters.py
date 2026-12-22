"""Embedded PDF outline (TOC) extraction into top-level chapter ranges."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass(frozen=True)
class ChapterRange:
    """Top-level chapter span mapped to 0-based page indices and printed labels."""

    title: str
    start_idx: int
    end_idx: int
    start_label: str
    end_label: str
    order_idx: int


def _page_label(doc: pymupdf.Document, page_idx: int) -> str:
    raw = doc[page_idx].get_label().strip()
    return raw if raw else str(page_idx + 1)


def extract_chapters(pdf_path: Path) -> list[ChapterRange]:
    """Extract top-level PDF bookmarks as contiguous chapter ranges.

    Uses ``doc.get_toc(simple=True)`` and keeps only level-1 entries pointing
    to valid pages. Returns an empty list when the PDF has no outline.
    """
    path = Path(pdf_path)
    if not path.is_file():
        raise FileNotFoundError(f"PDF file not found: {path}")

    try:
        doc = pymupdf.open(path)
    except Exception as exc:
        raise ValueError(f"Failed to open PDF '{path}': {exc}") from exc

    with doc:
        if not doc.is_pdf:
            raise ValueError(f"File is not a PDF: {path}")
        total_pages = len(doc)
        if total_pages == 0:
            return []

        raw_toc = doc.get_toc(simple=True)
        top_level: list[tuple[int, int, str]] = []
        for pos, entry in enumerate(raw_toc):
            if len(entry) < 3:
                continue
            level, title, page_1based = int(entry[0]), str(entry[1]).strip(), int(entry[2])
            if level != 1 or not title:
                continue
            if 1 <= page_1based <= total_pages:
                top_level.append((page_1based - 1, pos, title))

        if not top_level:
            return []

        # Sort by starting page while keeping original bookmark order for ties.
        top_level.sort(key=lambda item: (item[0], item[1]))

        chapters: list[ChapterRange] = []
        for idx, (start_idx, _pos, title) in enumerate(top_level):
            if idx + 1 < len(top_level):
                next_start = top_level[idx + 1][0]
                end_idx = max(start_idx, next_start - 1)
            else:
                end_idx = total_pages - 1

            chapters.append(
                ChapterRange(
                    title=title,
                    start_idx=start_idx,
                    end_idx=end_idx,
                    start_label=_page_label(doc, start_idx),
                    end_label=_page_label(doc, end_idx),
                    order_idx=idx,
                )
            )
        return chapters
