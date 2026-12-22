"""Lightweight embedded text-layer quality heuristics for legacy OCR detection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from indexer.extract import iter_pages

_ALLOWED_WHITESPACE_CTRL = frozenset({"\n", "\r", "\t"})


@dataclass(frozen=True)
class PageQuality:
    """Aggregate text-quality metrics for a single PDF page (no raw prose)."""

    page_idx: int
    char_count: int
    token_count: int
    replacement_char_ratio: float
    control_char_ratio: float
    avg_token_len: float
    single_char_ratio: float
    score: float
    needs_ocr_review: bool
    reasons: tuple[str, ...]


def score_page_text(
    page_idx: int,
    text: str,
    min_chars_for_text: int = 20,
) -> PageQuality:
    """Score extracted page text to flag sparse or garbled legacy-OCR layers."""
    total_chars = len(text)
    non_ws_chars = sum(1 for ch in text if not ch.isspace())
    tokens = text.split()
    token_count = len(tokens)

    if non_ws_chars < min_chars_for_text:
        return PageQuality(
            page_idx=page_idx,
            char_count=non_ws_chars,
            token_count=token_count,
            replacement_char_ratio=0.0,
            control_char_ratio=0.0,
            avg_token_len=(sum(len(t) for t in tokens) / token_count) if token_count else 0.0,
            single_char_ratio=(sum(1 for t in tokens if len(t) == 1) / token_count) if token_count else 0.0,
            score=0.0,
            needs_ocr_review=True,
            reasons=("sparse_text",),
        )

    replacement_count = text.count("\ufffd")
    control_count = sum(
        1 for ch in text if ord(ch) < 32 and ch not in _ALLOWED_WHITESPACE_CTRL
    )
    replacement_ratio = replacement_count / total_chars if total_chars else 0.0
    control_ratio = control_count / total_chars if total_chars else 0.0
    avg_token_len = sum(len(t) for t in tokens) / token_count if token_count else 0.0
    single_char_ratio = sum(1 for t in tokens if len(t) == 1) / token_count if token_count else 0.0

    reasons: list[str] = []
    penalty = 0.0

    if replacement_ratio > 0.02:
        reasons.append("high_replacement_chars")
        penalty += min(0.5, replacement_ratio * 4.0)
    if control_ratio > 0.01:
        reasons.append("high_control_chars")
        penalty += min(0.4, control_ratio * 5.0)
    if token_count >= 10 and avg_token_len < 2.5:
        reasons.append("fragmented_tokens")
        penalty += 0.35
    if token_count >= 10 and single_char_ratio > 0.35:
        reasons.append("single_char_spike")
        penalty += 0.30

    score = max(0.0, min(1.0, round(1.0 - penalty, 3)))
    return PageQuality(
        page_idx=page_idx,
        char_count=non_ws_chars,
        token_count=token_count,
        replacement_char_ratio=round(replacement_ratio, 4),
        control_char_ratio=round(control_ratio, 4),
        avg_token_len=round(avg_token_len, 2),
        single_char_ratio=round(single_char_ratio, 4),
        score=score,
        needs_ocr_review=bool(reasons),
        reasons=tuple(reasons),
    )


def assess_pdf_quality(
    pdf_path: Path,
    min_chars_for_text: int = 20,
) -> list[PageQuality]:
    """Stream a PDF page by page and return ``PageQuality`` records."""
    results: list[PageQuality] = []
    for page in iter_pages(pdf_path, min_chars_for_text=min_chars_for_text):
        joined = "\n".join(block.text for block in page.blocks)
        results.append(
            score_page_text(
                page_idx=page.page_idx,
                text=joined,
                min_chars_for_text=min_chars_for_text,
            )
        )
    return results
