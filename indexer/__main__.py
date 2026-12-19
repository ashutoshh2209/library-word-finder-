"""CLI entrypoint for ``python -m indexer``."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from indexer.build_index import scan_pdf_to_index
from indexer.extract import inspect_pdf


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

    return parser


def _format_labels_preview(labels: list[str], limit: int = 12) -> str:
    if len(labels) <= limit:
        return ", ".join(labels)
    head = ", ".join(labels[:8])
    tail = ", ".join(labels[-3:])
    return f"{head}, ..., {tail} ({len(labels)} total)"


def _cmd_inspect(pdf_path: Path) -> int:
    summary = inspect_pdf(pdf_path)
    print(f"PDF: {summary.pdf_path}")
    print(f"Pages: {summary.total_pages}")
    print(f"Labels: {_format_labels_preview(summary.page_labels)}")
    if summary.likely_scanned_pages:
        print(f"Likely scanned page indices: {summary.likely_scanned_pages}")
    else:
        print("Likely scanned page indices: none")
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    stats = scan_pdf_to_index(
        pdf_path=args.pdf_path,
        isbn13=args.isbn,
        output_dir=args.out,
        source_type=args.source_type,
        license_name=args.license_name,
        skip_isbn_check=args.skip_isbn_check,
    )
    pdf_ratio = (
        f"{stats.raw_pdf_bytes / stats.gzipped_bytes:.2f}x"
        if stats.gzipped_bytes > 0
        else "n/a"
    )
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


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            return _cmd_inspect(args.pdf_path)
        if args.command == "scan":
            return _cmd_scan(args)
        parser.error(f"Unknown command: {args.command}")
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
