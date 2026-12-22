"""CLI entrypoint for ``python -m indexer``."""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from indexer.build_index import (
    SCHEMA_VERSION,
    build_index,
    scan_pdf_to_index,
    validate_index_payload,
    validate_isbn13,
)
from indexer.chapters import extract_chapters
from indexer.codec import MAGIC as BIN_MAGIC, decode_index_bin, write_index_bin
from indexer.extract import inspect_pdf
from indexer.quality import assess_pdf_quality


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m indexer",
        description="Non-consumptive physical book PDF indexer.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Summarize PDF page count, labels, and likely-scanned pages (no text dumped).",
    )
    inspect_parser.add_argument("pdf_path", type=Path, help="Path to the input PDF file.")
    inspect_parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print aggregate summary as JSON.",
    )
    inspect_parser.add_argument(
        "--include-toc",
        action="store_true",
        help="Include top-level PDF outline chapter ranges (titles & page bounds only).",
    )
    inspect_parser.add_argument(
        "--include-quality",
        action="store_true",
        help="Include aggregate OCR/text-layer quality metrics and flagged page indices.",
    )

    scan_parser = subparsers.add_parser(
        "scan",
        help="Extract, clean, normalize, and write a gzipped .idx.json.gz index.",
    )
    scan_parser.add_argument("pdf_path", type=Path, help="Path to the input PDF file.")
    scan_parser.add_argument("--isbn", required=True, help="ISBN-13 identifier for the book.")
    scan_parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Output directory for {isbn13}.idx.json.gz.",
    )
    scan_parser.add_argument(
        "--source-type",
        default="open_access",
        help="Provenance category (default: open_access).",
    )
    scan_parser.add_argument(
        "--license",
        dest="license_name",
        default="CC-BY-4.0",
        help="License identifier (default: CC-BY-4.0).",
    )
    scan_parser.add_argument(
        "--skip-isbn-check",
        action="store_true",
        help="Skip ISBN-13 check-digit validation (e.g., for synthetic test books).",
    )
    scan_parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print benchmark summary as JSON.",
    )
    scan_parser.add_argument(
        "--format",
        choices=("json.gz", "bin"),
        default="json.gz",
        dest="output_format",
        help="Output index format (default: json.gz).",
    )

    verify_parser = subparsers.add_parser(
        "verify",
        help="Validate a .idx.json.gz (or .idx.json) file against the non-consumptive contract.",
    )
    verify_parser.add_argument(
        "index_path",
        type=Path,
        help="Path to the .idx.json.gz or .idx.json file.",
    )
    verify_parser.add_argument(
        "--skip-isbn-check",
        action="store_true",
        help="Skip ISBN-13 check-digit validation (e.g., for synthetic test indexes).",
    )
    verify_parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Print verification summary as JSON.",
    )

    return parser


def _format_labels_preview(labels: list[str], limit: int = 12) -> str:
    if len(labels) <= limit:
        return ", ".join(labels)
    head = ", ".join(labels[:8])
    tail = ", ".join(labels[-3:])
    return f"{head}, ..., {tail} ({len(labels)} total)"


def _cmd_inspect(
    pdf_path: Path,
    as_json: bool = False,
    include_toc: bool = False,
    include_quality: bool = False,
) -> int:
    summary = inspect_pdf(pdf_path)
    chapters = extract_chapters(pdf_path) if include_toc else None
    quality_rows = assess_pdf_quality(pdf_path) if include_quality else None
    quality_summary: dict[str, Any] | None = None
    if quality_rows is not None:
        flagged = [q.page_idx for q in quality_rows if q.needs_ocr_review]
        avg_score = (
            round(sum(q.score for q in quality_rows) / len(quality_rows), 3)
            if quality_rows
            else 0.0
        )
        quality_summary = {
            "avg_score": avg_score,
            "flagged_count": len(flagged),
            "flagged_pages": flagged,
        }

    if as_json:
        payload: dict[str, Any] = {
            "pdf_path": str(summary.pdf_path),
            "total_pages": summary.total_pages,
            "page_labels": summary.page_labels,
            "likely_scanned_pages": summary.likely_scanned_pages,
        }
        if chapters is not None:
            payload["chapters"] = [
                {
                    "title": ch.title,
                    "start_idx": ch.start_idx,
                    "end_idx": ch.end_idx,
                    "start_label": ch.start_label,
                    "end_label": ch.end_label,
                    "order_idx": ch.order_idx,
                }
                for ch in chapters
            ]
        if quality_summary is not None:
            payload["quality"] = quality_summary
        print(json.dumps(payload, indent=2))
        return 0

    print(f"PDF: {summary.pdf_path}")
    print(f"Pages: {summary.total_pages}")
    print(f"Labels: {_format_labels_preview(summary.page_labels)}")
    if summary.likely_scanned_pages:
        print(f"Likely scanned page indices: {summary.likely_scanned_pages}")
    else:
        print("Likely scanned page indices: none")
    if chapters is not None:
        if chapters:
            print("Chapters:")
            for ch in chapters:
                print(
                    f"  {ch.order_idx + 1}. {ch.title} "
                    f"(pp. {ch.start_label}-{ch.end_label}, idx {ch.start_idx}-{ch.end_idx})"
                )
        else:
            print("Chapters: none")
    if quality_summary is not None:
        flagged = quality_summary["flagged_pages"]
        print(
            f"Quality: avg_score={quality_summary['avg_score']:.3f} "
            f"| flagged={quality_summary['flagged_count']} "
            f"| pages={flagged if flagged else 'none'}"
        )
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    if args.output_format == "bin":
        import time

        start = time.perf_counter()
        raw_pdf_bytes = args.pdf_path.stat().st_size if args.pdf_path.is_file() else 0
        payload = build_index(
            pdf_path=args.pdf_path,
            isbn13=args.isbn,
            source_type=args.source_type,
            license_name=args.license_name,
            skip_isbn_check=args.skip_isbn_check,
        )
        out_path = args.out / f"{payload['isbn13']}.idx.bin"
        bin_bytes = write_index_bin(payload, out_path)
        elapsed = time.perf_counter() - start
        unique_terms = len(payload["terms"])
        total_tokens = sum(payload["page_token_counts"])
        if args.as_json:
            print(
                json.dumps(
                    {
                        "output_path": str(out_path),
                        "format": "bin",
                        "total_pages": payload["total_pages"],
                        "unique_terms": unique_terms,
                        "total_tokens": total_tokens,
                        "raw_pdf_bytes": raw_pdf_bytes,
                        "bin_bytes": bin_bytes,
                        "elapsed_seconds": round(elapsed, 3),
                    },
                    indent=2,
                )
            )
            return 0
        print(f"Output: {out_path} (format: bin)")
        print(f"Pages: {payload['total_pages']}")
        print(f"Unique terms: {unique_terms} | Total tokens: {total_tokens}")
        print(f"Raw PDF: {raw_pdf_bytes} B | Index BIN: {bin_bytes} B")
        print(f"Elapsed: {elapsed:.3f}s")
        return 0

    stats = scan_pdf_to_index(
        pdf_path=args.pdf_path,
        isbn13=args.isbn,
        output_dir=args.out,
        source_type=args.source_type,
        license_name=args.license_name,
        skip_isbn_check=args.skip_isbn_check,
    )
    pdf_ratio_val = (
        round(stats.raw_pdf_bytes / stats.gzipped_bytes, 2)
        if stats.gzipped_bytes > 0
        else None
    )
    if args.as_json:
        print(
            json.dumps(
                {
                    "output_path": str(stats.output_path),
                    "total_pages": stats.total_pages,
                    "likely_scanned_pages": stats.likely_scanned_pages,
                    "unique_terms": stats.unique_terms,
                    "total_tokens": stats.total_tokens,
                    "raw_pdf_bytes": stats.raw_pdf_bytes,
                    "uncompressed_json_bytes": stats.uncompressed_json_bytes,
                    "gzipped_bytes": stats.gzipped_bytes,
                    "json_gzip_ratio": round(stats.compression_ratio, 2),
                    "pdf_gzip_ratio": pdf_ratio_val,
                    "elapsed_seconds": round(stats.elapsed_seconds, 3),
                },
                indent=2,
            )
        )
        return 0

    pdf_ratio = f"{pdf_ratio_val:.2f}x" if pdf_ratio_val is not None else "n/a"
    print(f"Output: {stats.output_path}")
    print(f"Pages: {stats.total_pages} (likely scanned: {stats.likely_scanned_pages})")
    print(f"Unique terms: {stats.unique_terms} | Total tokens: {stats.total_tokens}")
    print(f"Raw PDF: {stats.raw_pdf_bytes} B")
    print(f"Index JSON: {stats.uncompressed_json_bytes} B")
    print(
        f"Index Gzip: {stats.gzipped_bytes} B "
        f"(JSON/gz: {stats.compression_ratio:.2f}x, PDF/gz: {pdf_ratio})"
    )
    print(f"Elapsed: {stats.elapsed_seconds:.3f}s")
    return 0


def _load_index_payload(index_path: Path) -> tuple[dict[str, Any], int]:
    if not index_path.is_file():
        raise FileNotFoundError(f"Index file not found: {index_path}")
    raw_bytes = index_path.read_bytes()
    file_bytes = len(raw_bytes)
    if index_path.suffix == ".gz" or raw_bytes[:2] == b"\x1f\x8b":
        try:
            raw_bytes = gzip.decompress(raw_bytes)
        except OSError as exc:
            raise ValueError(f"Failed to decompress gzip index '{index_path}': {exc}") from exc
    if raw_bytes[:4] == BIN_MAGIC or index_path.suffix == ".bin":
        return decode_index_bin(raw_bytes), file_bytes
    try:
        decoded = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Failed to decode UTF-8 index '{index_path}': {exc}") from exc
    try:
        payload = json.loads(decoded)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in index '{index_path}': {exc}") from exc
    return payload, file_bytes


def _cmd_verify(args: argparse.Namespace) -> int:
    payload, file_bytes = _load_index_payload(args.index_path)
    validate_index_payload(payload)

    if payload["schema_version"] != SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported schema_version '{payload['schema_version']}' "
            f"(expected '{SCHEMA_VERSION}')."
        )

    if not args.skip_isbn_check:
        validate_isbn13(payload["isbn13"])

    total_tokens = sum(payload["page_token_counts"])
    unique_terms = len(payload["terms"])
    result = {
        "valid": True,
        "index_path": str(args.index_path),
        "isbn13": payload["isbn13"],
        "schema_version": payload["schema_version"],
        "normalizer_version": payload["normalizer_version"],
        "ocr_version": payload["ocr_version"],
        "source_type": payload["source_type"],
        "license": payload["license"],
        "total_pages": payload["total_pages"],
        "unique_terms": unique_terms,
        "total_tokens": total_tokens,
        "file_bytes": file_bytes,
    }

    if args.as_json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"VALID: {args.index_path}")
    print(f"ISBN-13: {result['isbn13']} | License: {result['license']} ({result['source_type']})")
    print(
        f"Schema: {result['schema_version']} | Normalizer: {result['normalizer_version']} "
        f"| OCR: {result['ocr_version']}"
    )
    print(
        f"Pages: {result['total_pages']} | Unique terms: {unique_terms} "
        f"| Total tokens: {total_tokens} | File: {file_bytes} B"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            return _cmd_inspect(
                args.pdf_path,
                as_json=args.as_json,
                include_toc=args.include_toc,
                include_quality=args.include_quality,
            )
        if args.command == "scan":
            return _cmd_scan(args)
        if args.command == "verify":
            return _cmd_verify(args)
        parser.error(f"Unknown command: {args.command}")
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
