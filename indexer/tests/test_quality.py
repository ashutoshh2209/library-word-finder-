"""Tests for embedded text-layer quality scoring."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pymupdf

from indexer.quality import assess_pdf_quality, score_page_text

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_clean_digital_text_scores_high() -> None:
    text = (
        "Algorithms and graph traversal methods organize computational workloads "
        "efficiently across balanced trees, priority queues, and cached memory hierarchies."
    )
    q = score_page_text(0, text)
    assert q.score == 1.0
    assert q.needs_ocr_review is False
    assert q.reasons == ()


def test_garbled_legacy_ocr_triggers_review() -> None:
    garbled = "a b c \ufffd\ufffd\ufffd \x01\x02 d e f g h i j k l \ufffd\ufffd m n"
    q = score_page_text(1, garbled)
    assert q.needs_ocr_review is True
    assert q.score < 0.6
    assert "high_replacement_chars" in q.reasons
    assert "high_control_chars" in q.reasons
    assert "fragmented_tokens" in q.reasons
    assert "single_char_spike" in q.reasons


def test_sparse_page_flagged_for_ocr_review() -> None:
    q = score_page_text(2, "Fig 1")
    assert q.needs_ocr_review is True
    assert q.score == 0.0
    assert q.reasons == ("sparse_text",)


def test_assess_pdf_and_cli_include_quality(tmp_path: Path) -> None:
    pdf = tmp_path / "quality.pdf"
    doc = pymupdf.open()
    p0 = doc.new_page()
    p0.insert_text(
        (72, 180),
        "Clean digital textbook paragraph discussing distributed consensus protocols.",
        fontsize=11,
    )
    p1 = doc.new_page()
    p1.insert_text((72, 180), "Hi", fontsize=11)
    doc.save(pdf)
    doc.close()

    rows = assess_pdf_quality(pdf)
    assert len(rows) == 2
    assert rows[0].needs_ocr_review is False
    assert rows[1].needs_ocr_review is True

    proc = subprocess.run(
        [sys.executable, "-m", "indexer", "inspect", str(pdf), "--include-quality", "--json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["quality"]["flagged_count"] == 1
    assert data["quality"]["flagged_pages"] == [1]
    assert "distributed consensus" not in proc.stdout
