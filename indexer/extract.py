"""Streaming PDF block extractor built on PyMuPDF."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass(frozen=True)
class TextBlock:
    """A single extracted text block with page-space coordinates."""

    bbox: tuple[float, float, float, float]
    text: str


@dataclass(frozen=True)
class PageExtract:
    """Extracted blocks and lightweight metadata for one PDF page."""

    page_idx: int
    page_label: str
    width: float
    height: float
    blocks: list[TextBlock]
    char_count: int
    is_likely_scanned: bool


@dataclass(frozen=True)
class InspectSummary:
    """Non-consumptive summary metadata for a PDF file."""

    pdf_path: Path
    total_pages: int
    page_labels: list[str]
    likely_scanned_pages: list[int]


def _extract_page_blocks(page: pymupdf.Page) -> list[TextBlock]:
    """Extract non-empty text blocks in PyMuPDF reading order."""
    raw_blocks = page.get_text("blocks", sort=True)
    blocks: list[TextBlock] = []
    for raw in raw_blocks:
        # Block tuple: (x0, y0, x1, y1, text, block_no, block_type)
        # block_type == 0 is text; block_type == 1 is image.
        if len(raw) < 7 or raw[6] != 0:
            continue
        text = str(raw[4]).strip()
        if not text:
            continue
        bbox = (float(raw[0]), float(raw[1]), float(raw[2]), float(raw[3]))
        blocks.append(TextBlock(bbox=bbox, text=text))
    return blocks


def iter_pages(
    pdf_path: Path,
    min_chars_for_text: int = 20,
) -> Iterator[PageExtract]:
    """Stream extracted text blocks page by page without buffering the full PDF.

    Raises:
        FileNotFoundError: If ``pdf_path`` does not exist.
        ValueError: If the file cannot be opened as a valid PDF.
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
        for page_idx in range(len(doc)):
            page = doc[page_idx]
            rect = page.rect
            blocks = _extract_page_blocks(page)
            char_count = sum(len("".join(b.text.split())) for b in blocks)
            raw_label = page.get_label().strip()
            page_label = raw_label if raw_label else str(page_idx + 1)
            yield PageExtract(
                page_idx=page_idx,
                page_label=page_label,
                width=float(rect.width),
                height=float(rect.height),
                blocks=blocks,
                char_count=char_count,
                is_likely_scanned=char_count < min_chars_for_text,
            )


def inspect_pdf(
    pdf_path: Path,
    min_chars_for_text: int = 20,
) -> InspectSummary:
    """Return page count, detected labels, and likely-scanned page indices."""
    labels: list[str] = []
    likely_scanned: list[int] = []
    for page in iter_pages(pdf_path, min_chars_for_text=min_chars_for_text):
        labels.append(page.page_label)
        if page.is_likely_scanned:
            likely_scanned.append(page.page_idx)
    return InspectSummary(
        pdf_path=Path(pdf_path),
        total_pages=len(labels),
        page_labels=labels,
        likely_scanned_pages=likely_scanned,
    )
