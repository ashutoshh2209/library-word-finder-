"""Benchmark .idx.json.gz vs binary delta-gap .idx.bin codecs.

Usage:
    python scripts/bench_codecs.py --synthetic [--input-dir data/raw] [--out docs/codec_benchmarks.csv]
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from indexer.build_index import build_index
from indexer.codec import decode_index_bin, encode_index_bin
from scripts.benchmark import _generate_synthetic_pdf, _sanitize_label

CSV_COLUMNS = [
    "label",
    "source_kind",
    "total_pages",
    "unique_terms",
    "json_bytes",
    "json_gz_bytes",
    "bin_bytes",
    "bin_gz_bytes",
    "json_gz_encode_ms",
    "json_gz_decode_ms",
    "bin_encode_ms",
    "bin_decode_ms",
    "bin_gz_encode_ms",
    "bin_gz_decode_ms",
]


def _median_ms(fn, iterations: int = 15) -> float:
    samples: list[float] = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t0) * 1000.0)
    return round(statistics.median(samples), 3)


def benchmark_payload(
    label: str,
    source_kind: str,
    payload: dict[str, Any],
    iterations: int = 15,
) -> dict[str, object]:
    """Measure raw/gzipped sizes and median encode/decode latency for one payload."""
    json_bytes = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    json_gz_bytes = gzip.compress(json_bytes, mtime=0)
    bin_bytes = encode_index_bin(payload)
    bin_gz_bytes = gzip.compress(bin_bytes, mtime=0)

    def _enc_json_gz() -> bytes:
        return gzip.compress(
            json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
            mtime=0,
        )

    def _dec_json_gz() -> dict[str, Any]:
        return json.loads(gzip.decompress(json_gz_bytes).decode("utf-8"))

    def _enc_bin() -> bytes:
        return encode_index_bin(payload)

    def _dec_bin() -> dict[str, Any]:
        return decode_index_bin(bin_bytes)

    def _enc_bin_gz() -> bytes:
        return gzip.compress(encode_index_bin(payload), mtime=0)

    def _dec_bin_gz() -> dict[str, Any]:
        return decode_index_bin(gzip.decompress(bin_gz_bytes))

    return {
        "label": label,
        "source_kind": source_kind,
        "total_pages": payload["total_pages"],
        "unique_terms": len(payload["terms"]),
        "json_bytes": len(json_bytes),
        "json_gz_bytes": len(json_gz_bytes),
        "bin_bytes": len(bin_bytes),
        "bin_gz_bytes": len(bin_gz_bytes),
        "json_gz_encode_ms": f"{_median_ms(_enc_json_gz, iterations):.3f}",
        "json_gz_decode_ms": f"{_median_ms(_dec_json_gz, iterations):.3f}",
        "bin_encode_ms": f"{_median_ms(_enc_bin, iterations):.3f}",
        "bin_decode_ms": f"{_median_ms(_dec_bin, iterations):.3f}",
        "bin_gz_encode_ms": f"{_median_ms(_enc_bin_gz, iterations):.3f}",
        "bin_gz_decode_ms": f"{_median_ms(_dec_bin_gz, iterations):.3f}",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare .idx.json.gz vs .idx.bin size and median encode/decode latency.",
    )
    parser.add_argument(
        "--synthetic",
        action="store_true",
        help="Generate and benchmark synthetic 50, 150, and 300-page PDFs.",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=None,
        help="Optional directory of real local PDFs (e.g., data/raw).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "docs" / "codec_benchmarks.csv",
        help="Output CSV path (default: docs/codec_benchmarks.csv).",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=15,
        help="Timing iterations per codec for median latency (default: 15).",
    )
    args = parser.parse_args(argv)

    if not args.synthetic and args.input_dir is None:
        parser.error("Specify --synthetic and/or --input-dir.")

    rows: list[dict[str, object]] = []
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        if args.synthetic:
            for pages, seed in ((50, 42), (150, 43), (300, 44)):
                pdf_path = _generate_synthetic_pdf(tmp / f"syn_{pages}.pdf", pages, seed)
                payload = build_index(
                    pdf_path=pdf_path,
                    isbn13=f"97800000{pages:05d}",
                    source_type="synthetic_demo",
                    license_name="CC0-1.0",
                    skip_isbn_check=True,
                )
                rows.append(
                    benchmark_payload(
                        f"synthetic-{pages}p",
                        "synthetic_benchmark",
                        payload,
                        iterations=args.iterations,
                    )
                )

        if args.input_dir is not None and args.input_dir.is_dir():
            for idx, pdf_path in enumerate(sorted(args.input_dir.glob("*.pdf")), start=1):
                payload = build_index(
                    pdf_path=pdf_path,
                    isbn13=f"97899999{idx:05d}",
                    source_type="open_access",
                    license_name="CC-BY-4.0",
                    skip_isbn_check=True,
                )
                rows.append(
                    benchmark_payload(
                        _sanitize_label(f"real-{idx}-{pdf_path.stem}"),
                        "real_pdf",
                        payload,
                        iterations=args.iterations,
                    )
                )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} codec benchmark row(s) to {args.out}")
    for r in rows:
        print(
            f"  {r['label']}: json={r['json_bytes']} B | json.gz={r['json_gz_bytes']} B "
            f"| bin={r['bin_bytes']} B | bin.gz={r['bin_gz_bytes']} B "
            f"| dec(json.gz)={r['json_gz_decode_ms']}ms | dec(bin)={r['bin_decode_ms']}ms "
            f"| dec(bin.gz)={r['bin_gz_decode_ms']}ms"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
