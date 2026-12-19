"""Two-pass PDF page cleaner: header/footer stripping, ligature & hyphen fixes."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from indexer.extract import PageExtract, TextBlock, iter_pages

_STANDALONE_DIGITS_RE = re.compile(r"\b\d+\b")
_WHITESPACE_RE = re.compile(r"\s+")
_HORIZ_WHITESPACE_RE = re.compile(r"[ \t]+")
_EXCESS_NEWLINES_RE = re.compile(r"\n{3,}")
_LINE_END_HYPHEN_RE = re.compile(r"([A-Za-z])[-\u00ad][ \t]*\n[ \t]*([A-Za-z])")
_ROMAN_NUMERAL_RE = re.compile(
    r"^(?=[ivxlcdm]+$)m{0,4}(cm|cd|d?c{0,3})(xc|xl|l?x{0,3})(ix|iv|v?i{0,3})$",
    re.IGNORECASE,
)
_BARE_ARABIC_RE = re.compile(r"^\d{1,5}$")
_DECORATION_CHARS = " \t\r\n-–—[]()|·•."


@dataclass(frozen=True)
class CleanedPage:
    """Cleaned body text and non-consumptive page metadata."""

    page_idx: int
    page_label: str
    body_text: str
    content_hash: str
    stripped_header_count: int
    stripped_footer_count: int
    is_likely_scanned: bool


def clean_text(text: str) -> str:
    """Normalize ligatures, rejoin line-end hyphens, and tidy whitespace.

    Inline hyphens on the same line (e.g., ``read-only``) are preserved so
    downstream tokenization can apply its single documented rule.
    """
    normalized = unicodedata.normalize("NFKC", text)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    # Rejoin words broken across lines by a hyphen or soft hyphen.
    # Loop handles rare chained breaks without backtracking issues.
    while True:
        rejoined = _LINE_END_HYPHEN_RE.sub(r"\1\2", normalized)
        if rejoined == normalized:
            break
        normalized = rejoined

    lines = [_HORIZ_WHITESPACE_RE.sub(" ", line).strip() for line in normalized.split("\n")]
    joined = "\n".join(lines)
    joined = _EXCESS_NEWLINES_RE.sub("\n\n", joined)
    return joined.strip()


def normalize_band_signature(text: str) -> str:
    """Produce a number-insensitive signature for header/footer band blocks."""
    normalized = unicodedata.normalize("NFKC", text).lower()
    without_digits = _STANDALONE_DIGITS_RE.sub("", normalized)
    return _WHITESPACE_RE.sub(" ", without_digits).strip()


def is_bare_page_number(text: str) -> bool:
    """Return True if a band block is just a standalone Arabic or Roman page number."""
    normalized = unicodedata.normalize("NFKC", text).strip()
    core = normalized.strip(_DECORATION_CHARS)
    if not core:
        return False
    return bool(_BARE_ARABIC_RE.match(core) or _ROMAN_NUMERAL_RE.match(core))


def _block_band(
    block: TextBlock,
    page_height: float,
    header_band: float,
    footer_band: float,
) -> str | None:
    """Return ``'header'``, ``'footer'``, or ``None`` for a block's vertical position."""
    if page_height <= 0:
        return None
    _, y0, _, y1 = block.bbox
    if y1 <= page_height * header_band:
        return "header"
    if y0 >= page_height * (1.0 - footer_band):
        return "footer"
    return None


def compute_content_hash(body_text: str) -> str:
    """Return the first 16 lowercase hex chars of SHA-256 of normalized body text."""
    return hashlib.sha256(body_text.encode("utf-8")).hexdigest()[:16]


def detect_repeating_band_signatures(
    pdf_path: Path,
    header_band: float = 0.10,
    footer_band: float = 0.10,
    min_repeat_ratio: float = 0.30,
    min_repeat_pages: int = 3,
    min_chars_for_text: int = 20,
) -> tuple[frozenset[str], frozenset[str], int]:
    """Pass 1: detect repeating header and footer signatures with low RAM usage.

    Only normalized candidate signatures in the top/bottom bands are retained;
    full document body text is never buffered.

    When ``total_pages < 2``, no signature can repeat across pages and empty sets
    are returned. Otherwise, a signature must appear on at least
    ``min(min_repeat_pages, max(2, total_pages))`` pages AND on at least
    ``min_repeat_ratio`` of ``total_pages``.
    """
    header_counts: Counter[str] = Counter()
    footer_counts: Counter[str] = Counter()
    total_pages = 0

    for page in iter_pages(pdf_path, min_chars_for_text=min_chars_for_text):
        total_pages += 1
        seen_headers: set[str] = set()
        seen_footers: set[str] = set()
        for block in page.blocks:
            band = _block_band(block, page.height, header_band, footer_band)
            if band is None:
                continue
            sig = normalize_band_signature(block.text)
            if not sig:
                continue
            if band == "header":
                seen_headers.add(sig)
            else:
                seen_footers.add(sig)
        header_counts.update(seen_headers)
        footer_counts.update(seen_footers)

    if total_pages < 2:
        return frozenset(), frozenset(), total_pages

    effective_min_pages = min(min_repeat_pages, max(2, total_pages))

    def _select(counts: Counter[str]) -> frozenset[str]:
        return frozenset(
            sig
            for sig, count in counts.items()
            if count >= effective_min_pages and (count / total_pages) >= min_repeat_ratio
        )

    return _select(header_counts), _select(footer_counts), total_pages


def _clean_single_page(
    page: PageExtract,
    header_sigs: frozenset[str],
    footer_sigs: frozenset[str],
    header_band: float,
    footer_band: float,
) -> CleanedPage:
    """Drop matched header/footer blocks from one page and clean remaining body text."""
    body_blocks: list[str] = []
    stripped_headers = 0
    stripped_footers = 0

    for block in page.blocks:
        band = _block_band(block, page.height, header_band, footer_band)
        if band == "header":
            sig = normalize_band_signature(block.text)
            if is_bare_page_number(block.text) or (sig and sig in header_sigs):
                stripped_headers += 1
                continue
        elif band == "footer":
            sig = normalize_band_signature(block.text)
            if is_bare_page_number(block.text) or (sig and sig in footer_sigs):
                stripped_footers += 1
                continue
        body_blocks.append(block.text)

    body_text = clean_text("\n\n".join(body_blocks))
    return CleanedPage(
        page_idx=page.page_idx,
        page_label=page.page_label,
        body_text=body_text,
        content_hash=compute_content_hash(body_text),
        stripped_header_count=stripped_headers,
        stripped_footer_count=stripped_footers,
        is_likely_scanned=page.is_likely_scanned,
    )


def clean_pages(
    pdf_path: Path,
    header_band: float = 0.10,
    footer_band: float = 0.10,
    min_repeat_ratio: float = 0.30,
    min_repeat_pages: int = 3,
    min_chars_for_text: int = 20,
) -> Iterator[CleanedPage]:
    """Two-pass streaming page cleaner yielding ``CleanedPage`` instances."""
    header_sigs, footer_sigs, _ = detect_repeating_band_signatures(
        pdf_path,
        header_band=header_band,
        footer_band=footer_band,
        min_repeat_ratio=min_repeat_ratio,
        min_repeat_pages=min_repeat_pages,
        min_chars_for_text=min_chars_for_text,
    )
    for page in iter_pages(pdf_path, min_chars_for_text=min_chars_for_text):
        yield _clean_single_page(
            page,
            header_sigs=header_sigs,
            footer_sigs=footer_sigs,
            header_band=header_band,
            footer_band=footer_band,
        )
