"""Smoke test for scripts/bench_codecs.py codec comparison runner."""

from __future__ import annotations

import csv
from pathlib import Path

import pymupdf

from indexer.build_index import build_index
from scripts.bench_codecs import CSV_COLUMNS, benchmark_payload, main


def test_bench_codecs_smoke(tmp_path: Path) -> None:
    pdf = tmp_path / "tiny.pdf"
    doc = pymupdf.open()
    for i in range(2):
        page = doc.new_page()
        page.insert_text((72, 180), f"Synthetic benchmark text page {i} with graph algorithms.", fontsize=11)
    doc.save(pdf)
    doc.close()

    payload = build_index(pdf, isbn13="9780306406157")
    row = benchmark_payload("tiny-2p", "synthetic_benchmark", payload, iterations=2)
    assert int(row["json_bytes"]) > 0
    assert int(row["bin_bytes"]) > 0
    assert int(row["json_gz_bytes"]) > 0
    assert int(row["bin_gz_bytes"]) > 0

    out_csv = tmp_path / "codec.csv"
    rc = main(["--input-dir", str(tmp_path), "--out", str(out_csv), "--iterations", "2"])
    assert rc == 0
    with out_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == CSV_COLUMNS
        rows = list(reader)
    assert len(rows) == 1
    assert rows[0]["source_kind"] == "real_pdf"
