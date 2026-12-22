"""Idempotent metadata catalog & synthetic demo seed loader.

Usage:
    python -m backend.scripts.seed [--demo]
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pymupdf
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.config import Settings
from backend.app.db import create_session_factory, get_engine, init_db
from backend.app.models import Book, BookTermSummary, Chapter
from indexer.build_index import (
    scan_pdf_to_index,
    validate_index_payload,
    validate_isbn13,
)

DEMO_CC_BY_ISBN = "9780306406157"
DEMO_CC_BY_NC_ISBN = "9781861972712"
DEMO_METADATA_ONLY_ISBN = "9780131103627"


@dataclass(frozen=True)
class SeedSummary:
    """Summary counters emitted after running the seed loader."""

    books_processed: int
    books_created: int
    books_updated: int
    demo_indexes_generated: int


def _resolve_blob_in_dir(index_dir: Path, blob_name: str) -> Path:
    root = index_dir.resolve()
    if not blob_name or Path(blob_name).is_absolute():
        raise ValueError(f"Index blob path must be a relative filename inside INDEX_DIR: {blob_name!r}")
    candidate = (root / blob_name).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError(f"Index blob path escapes INDEX_DIR: {blob_name!r}")
    return candidate


def _load_and_validate_index_gz(blob_path: Path) -> dict[str, Any]:
    raw = gzip.decompress(blob_path.read_bytes()).decode("utf-8")
    payload = json.loads(raw)
    validate_index_payload(payload)
    return payload


def _make_demo_pdf(
    pdf_path: Path,
    header_text: str,
    bodies: list[str],
    roman_front_matter: int = 0,
) -> Path:
    doc = pymupdf.open()
    for idx, body in enumerate(bodies):
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 40), header_text, fontsize=11)
        page.insert_text((72, 180), body, fontsize=11)
        footer_text = f"{idx + 1}" if idx >= roman_front_matter else ["i", "ii", "iii", "iv"][idx]
        page.insert_text((300, 760), footer_text, fontsize=11)

    if roman_front_matter > 0:
        doc.set_page_labels(
            [
                {"startpage": 0, "prefix": "", "style": "r", "firstpagenum": 1},
                {"startpage": roman_front_matter, "prefix": "", "style": "D", "firstpagenum": 1},
            ]
        )
    doc.save(pdf_path)
    doc.close()
    return pdf_path


def _generate_demo_entries(index_dir: Path) -> list[dict[str, Any]]:
    """Build two synthetic full-index demo books via the real indexer pipeline plus one metadata-only entry."""
    index_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)

        pdf_cc_by = _make_demo_pdf(
            tmp / "demo_algorithms.pdf",
            header_text="Synthetic Demo Header",
            roman_front_matter=2,
            bodies=[
                "Preface introducing this synthetic demo book for testing search.",
                "Overview describing chapters on algorithms, graphs, and dynamic tables.",
                "Algorithms analyze runtime complexity and memory bounds carefully.",
                "Graph traversal uses breadth-first queues and depth-first stacks.",
                "Dynamic programming stores overlapping subproblem results in arrays.",
                "Caching improves algorithm throughput on large graph workloads.",
            ],
        )
        scan_pdf_to_index(
            pdf_path=pdf_cc_by,
            isbn13=DEMO_CC_BY_ISBN,
            output_dir=index_dir,
            source_type="synthetic_demo",
            license_name="CC-BY-4.0",
        )
        entries.append(
            {
                "isbn13": DEMO_CC_BY_ISBN,
                "title": "Synthetic Demo: Foundations of Algorithms",
                "author": "Library Word Finder Demo",
                "edition": "Demo Edition 1",
                "source_type": "synthetic_demo",
                "license": "CC-BY-4.0",
                "coverage_tier": "full_index",
                "index_blob_path": f"{DEMO_CC_BY_ISBN}.idx.json.gz",
                "chapters": [
                    {"title": "Introduction", "start_page": 1, "end_page": 1, "order_idx": 0},
                    {"title": "Graph Traversal", "start_page": 2, "end_page": 2, "order_idx": 1},
                    {"title": "Dynamic Programming", "start_page": 3, "end_page": 4, "order_idx": 2},
                ],
            }
        )

        pdf_nc = _make_demo_pdf(
            tmp / "demo_distributed.pdf",
            header_text="Synthetic NC Demo Header",
            roman_front_matter=0,
            bodies=[
                "Consensus protocols coordinate state machines across replicated nodes.",
                "Replication trades consistency guarantees against network partition latency.",
                "Leader election uses randomized timeouts to recover from node failures.",
                "Snapshots compact commit logs for faster consensus recovery.",
            ],
        )
        scan_pdf_to_index(
            pdf_path=pdf_nc,
            isbn13=DEMO_CC_BY_NC_ISBN,
            output_dir=index_dir,
            source_type="synthetic_demo",
            license_name="CC-BY-NC-4.0",
        )
        entries.append(
            {
                "isbn13": DEMO_CC_BY_NC_ISBN,
                "title": "Synthetic Demo: Distributed Systems Notes (Non-Commercial)",
                "author": "Library Word Finder Demo",
                "edition": "Demo Edition 1",
                "source_type": "synthetic_demo",
                "license": "CC-BY-NC-4.0",
                "coverage_tier": "full_index",
                "index_blob_path": f"{DEMO_CC_BY_NC_ISBN}.idx.json.gz",
                "chapters": [
                    {"title": "Consensus", "start_page": 1, "end_page": 2, "order_idx": 0},
                    {"title": "Replication", "start_page": 3, "end_page": 4, "order_idx": 1},
                ],
            }
        )

    entries.append(
        {
            "isbn13": DEMO_METADATA_ONLY_ISBN,
            "title": "Synthetic Demo: Systems Programming Catalog Entry",
            "author": "Library Word Finder Demo",
            "edition": "Catalog Only",
            "total_pages": 272,
            "source_type": "synthetic_demo",
            "license": "CC-BY-4.0",
            "coverage_tier": "metadata_only",
            "index_blob_path": None,
            "chapters": [
                {"title": "Overview", "start_page": 1, "end_page": 20, "order_idx": 0},
            ],
        }
    )
    return entries


def _load_catalog_entries(catalog_path: Path) -> list[dict[str, Any]]:
    if not catalog_path.is_file():
        return []
    raw = json.loads(catalog_path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict) and isinstance(raw.get("books"), list):
        return raw["books"]
    raise ValueError(f"Invalid catalog JSON format in {catalog_path}: expected list or object with 'books' list.")


def _upsert_book(db: Session, entry: dict[str, Any], index_dir: Path) -> bool:
    """Insert or update a book and its chapters idempotently. Returns True if newly created."""
    isbn13 = validate_isbn13(str(entry["isbn13"]))
    coverage_tier = str(entry["coverage_tier"])
    blob_name = entry.get("index_blob_path")

    schema_version = entry.get("schema_version")
    normalizer_version = entry.get("normalizer_version")
    ocr_version = entry.get("ocr_version")
    total_pages = entry.get("total_pages")

    payload: dict[str, Any] | None = None
    if coverage_tier == "full_index":
        if not blob_name:
            raise ValueError(f"full_index book {isbn13} must specify 'index_blob_path'.")
        blob_path = _resolve_blob_in_dir(index_dir, str(blob_name))
        if not blob_path.is_file():
            raise FileNotFoundError(f"Index blob not found for {isbn13}: {blob_path}")
        payload = _load_and_validate_index_gz(blob_path)
        schema_version = payload["schema_version"]
        normalizer_version = payload["normalizer_version"]
        ocr_version = payload["ocr_version"]
        total_pages = payload["total_pages"]
        blob_name = str(blob_name)
    else:
        blob_name = None

    book = db.scalar(select(Book).where(Book.isbn13 == isbn13))
    created = book is None
    if book is None:
        book = Book(
            isbn13=isbn13,
            title=str(entry["title"]),
            author=str(entry["author"]),
            edition=entry.get("edition"),
            total_pages=total_pages,
            source_type=str(entry["source_type"]),
            license=str(entry["license"]),
            coverage_tier=coverage_tier,
            index_blob_path=blob_name,
            schema_version=schema_version,
            normalizer_version=normalizer_version,
            ocr_version=ocr_version,
        )
        db.add(book)
        db.flush()
    else:
        book.title = str(entry["title"])
        book.author = str(entry["author"])
        book.edition = entry.get("edition")
        book.total_pages = total_pages
        book.source_type = str(entry["source_type"])
        book.license = str(entry["license"])
        book.coverage_tier = coverage_tier
        book.index_blob_path = blob_name
        book.schema_version = schema_version
        book.normalizer_version = normalizer_version
        book.ocr_version = ocr_version

    desired_chapters = sorted(
        entry.get("chapters", []),
        key=lambda ch: int(ch["order_idx"]),
    )
    desired_tuples = [
        (str(ch["title"]), int(ch["start_page"]), int(ch["end_page"]), int(ch["order_idx"]))
        for ch in desired_chapters
    ]
    existing_tuples = [
        (ch.title, ch.start_page, ch.end_page, ch.order_idx)
        for ch in sorted(book.chapters, key=lambda c: c.order_idx)
    ]
    if existing_tuples != desired_tuples:
        book.chapters.clear()
        db.flush()
        for title, start_page, end_page, order_idx in desired_tuples:
            book.chapters.append(
                Chapter(
                    title=title,
                    start_page=start_page,
                    end_page=end_page,
                    order_idx=order_idx,
                )
            )

    # Idempotently refresh book-level term summaries (1 row per term per book).
    db.execute(delete(BookTermSummary).where(BookTermSummary.book_id == book.id))
    if payload is not None:
        db.add_all(
            [
                BookTermSummary(
                    book_id=book.id,
                    term=term[:128],
                    total_hits=sum(count for _, count in postings),
                    matched_pages=len(postings),
                )
                for term, postings in payload["terms"].items()
            ]
        )

    return created


def seed_database(settings: Settings, include_demo: bool = False) -> SeedSummary:
    """Seed catalog metadata (and optional synthetic demo books) idempotently."""
    db_engine = get_engine(settings.database_url)
    session_factory = create_session_factory(db_engine)
    init_db(db_engine)

    entries = _load_catalog_entries(settings.catalog_path)
    demo_indexes_generated = 0
    if include_demo:
        demo_entries = _generate_demo_entries(settings.index_dir)
        demo_indexes_generated = sum(1 for e in demo_entries if e["coverage_tier"] == "full_index")
        entries.extend(demo_entries)

    created_count = 0
    updated_count = 0
    try:
        with session_factory() as db:
            for entry in entries:
                if _upsert_book(db, entry, settings.index_dir):
                    created_count += 1
                else:
                    updated_count += 1
            db.commit()
    finally:
        db_engine.dispose()

    return SeedSummary(
        books_processed=len(entries),
        books_created=created_count,
        books_updated=updated_count,
        demo_indexes_generated=demo_indexes_generated,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m backend.scripts.seed",
        description="Idempotently seed book metadata (and optional synthetic demo books).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Generate synthetic demo books (CC-BY-4.0, CC-BY-NC-4.0, metadata-only) via the indexer.",
    )
    args = parser.parse_args(argv)

    try:
        summary = seed_database(Settings(), include_demo=args.demo)
    except (FileNotFoundError, ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        f"Seed complete: {summary.books_processed} processed "
        f"({summary.books_created} created, {summary.books_updated} updated, "
        f"{summary.demo_indexes_generated} demo index blobs generated)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
