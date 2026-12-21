"""Subprocess CLI tests for ``indexer verify`` and ``--json`` summary modes."""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
from pathlib import Path

import pymupdf

REPO_ROOT = Path(__file__).resolve().parents[2]
VALID_ISBN = "9780306406157"


def _make_pdf(path: Path) -> Path:
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 180), "Algorithms and graphs optimize memory performance.", fontsize=11)
    doc.save(path)
    doc.close()
    return path


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "indexer", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )


def test_cli_inspect_scan_and_verify_json_mode(tmp_path: Path) -> None:
    pdf_path = _make_pdf(tmp_path / "sample.pdf")
    out_dir = tmp_path / "idx"

    insp = _run_cli("inspect", str(pdf_path), "--json")
    assert insp.returncode == 0, insp.stderr
    insp_data = json.loads(insp.stdout)
    assert insp_data["total_pages"] == 1
    assert insp_data["page_labels"] == ["1"]

    scan = _run_cli("scan", str(pdf_path), "--isbn", VALID_ISBN, "--out", str(out_dir), "--json")
    assert scan.returncode == 0, scan.stderr
    scan_data = json.loads(scan.stdout)
    assert scan_data["total_pages"] == 1
    assert scan_data["unique_terms"] > 0
    idx_file = Path(scan_data["output_path"])
    assert idx_file.is_file()

    ver_text = _run_cli("verify", str(idx_file))
    assert ver_text.returncode == 0, ver_text.stderr
    assert "VALID:" in ver_text.stdout
    # Must never print vocabulary terms or body prose.
    assert "algorithm" not in ver_text.stdout.lower()

    ver_json = _run_cli("verify", str(idx_file), "--json")
    assert ver_json.returncode == 0, ver_json.stderr
    ver_data = json.loads(ver_json.stdout)
    assert ver_data["valid"] is True
    assert ver_data["isbn13"] == VALID_ISBN
    assert ver_data["schema_version"] == "1.0"
    assert "terms" not in ver_data


def test_cli_verify_rejects_tampered_and_corrupt_blobs(tmp_path: Path) -> None:
    pdf_path = _make_pdf(tmp_path / "sample.pdf")
    out_dir = tmp_path / "idx"
    scan = _run_cli("scan", str(pdf_path), "--isbn", VALID_ISBN, "--out", str(out_dir))
    assert scan.returncode == 0, scan.stderr
    idx_file = out_dir / f"{VALID_ISBN}.idx.json.gz"
    payload = json.loads(gzip.decompress(idx_file.read_bytes()).decode("utf-8"))

    # Tampered extra key (non-consumptive violation)
    tampered = dict(payload, snippet="leaked prose")
    tampered_path = tmp_path / "tampered.idx.json.gz"
    tampered_path.write_bytes(gzip.compress(json.dumps(tampered).encode("utf-8")))
    res = _run_cli("verify", str(tampered_path))
    assert res.returncode != 0
    assert "unexpected keys" in res.stderr.lower()

    # Unsupported schema_version
    bad_schema = dict(payload, schema_version="9.9")
    bad_schema_path = tmp_path / "bad_schema.idx.json.gz"
    bad_schema_path.write_bytes(gzip.compress(json.dumps(bad_schema).encode("utf-8")))
    res2 = _run_cli("verify", str(bad_schema_path))
    assert res2.returncode != 0
    assert "schema_version" in res2.stderr.lower()

    # Invalid ISBN checksum
    bad_isbn = dict(payload, isbn13="9780306406150")
    bad_isbn_path = tmp_path / "bad_isbn.idx.json.gz"
    bad_isbn_path.write_bytes(gzip.compress(json.dumps(bad_isbn).encode("utf-8")))
    res3 = _run_cli("verify", str(bad_isbn_path))
    assert res3.returncode != 0
    assert "check digit" in res3.stderr.lower()

    # Corrupt gzip bytes
    corrupt = tmp_path / "corrupt.idx.json.gz"
    corrupt.write_bytes(b"\x1f\x8bnot-real-gzip")
    res4 = _run_cli("verify", str(corrupt))
    assert res4.returncode != 0

    # Missing file
    res5 = _run_cli("verify", str(tmp_path / "missing.idx.json.gz"))
    assert res5.returncode != 0
