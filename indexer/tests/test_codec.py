"""Round-trip, boundary, corruption, and CLI tests for the .idx.bin codec."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pymupdf
import pytest

from indexer.codec import MAGIC, decode_index_bin, encode_index_bin, read_index_bin, write_index_bin

REPO_ROOT = Path(__file__).resolve().parents[2]
VALID_ISBN = "9780306406157"


def _sample_payload(total_pages: int, terms: dict[str, list[list[int]]]) -> dict:
    return {
        "schema_version": "1.0",
        "normalizer_version": "1.0.0",
        "ocr_version": "none",
        "isbn13": VALID_ISBN,
        "source_type": "synthetic_demo",
        "license": "CC-BY-4.0",
        "total_pages": total_pages,
        "page_labels": [str(i + 1) for i in range(total_pages)],
        "page_hashes": [f"{i:08x}" for i in range(total_pages)],
        "page_token_counts": [10 for _ in range(total_pages)],
        "terms": terms,
    }


def test_round_trip_with_large_page_gaps_and_unicode_term(tmp_path: Path) -> None:
    payload = _sample_payload(
        total_pages=5000,
        terms={
            "algorithm": [[0, 1], [128, 3], [4999, 250]],
            "c++": [[5, 2], [2500, 1]],
            "tcp/ip": [[42, 4]],
        },
    )
    bin_path = tmp_path / "large.idx.bin"
    size = write_index_bin(payload, bin_path)
    assert size > 0
    assert bin_path.read_bytes()[:4] == MAGIC
    assert read_index_bin(bin_path) == payload


def test_round_trip_empty_terms() -> None:
    payload = _sample_payload(total_pages=2, terms={})
    encoded = encode_index_bin(payload)
    assert decode_index_bin(encoded) == payload


def test_decode_rejects_bad_magic_version_truncation_and_trailing_bytes() -> None:
    valid = encode_index_bin(_sample_payload(total_pages=2, terms={"graph": [[0, 1], [1, 2]]}))

    with pytest.raises(ValueError, match="magic"):
        decode_index_bin(b"XXXX" + valid[4:])

    with pytest.raises(ValueError, match="version"):
        decode_index_bin(valid[:4] + b"\x09" + valid[5:])

    with pytest.raises(ValueError, match="Truncated"):
        decode_index_bin(valid[:5])

    with pytest.raises(ValueError, match="Truncated"):
        decode_index_bin(valid[:-2])

    with pytest.raises(ValueError, match="trailing bytes"):
        decode_index_bin(valid + b"\x00")


def test_cli_scan_bin_format_and_verify(tmp_path: Path) -> None:
    pdf = tmp_path / "book.pdf"
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text((72, 180), "Distributed algorithms scale graph storage efficiently.", fontsize=11)
    doc.save(pdf)
    doc.close()

    out_dir = tmp_path / "out"
    scan = subprocess.run(
        [
            sys.executable,
            "-m",
            "indexer",
            "scan",
            str(pdf),
            "--isbn",
            VALID_ISBN,
            "--out",
            str(out_dir),
            "--format",
            "bin",
            "--json",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert scan.returncode == 0, scan.stderr
    scan_data = json.loads(scan.stdout)
    assert scan_data["format"] == "bin"
    bin_file = Path(scan_data["output_path"])
    assert bin_file.suffix == ".bin" and bin_file.is_file()

    verify = subprocess.run(
        [sys.executable, "-m", "indexer", "verify", str(bin_file), "--json"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert verify.returncode == 0, verify.stderr
    vdata = json.loads(verify.stdout)
    assert vdata["valid"] is True
    assert vdata["isbn13"] == VALID_ISBN
