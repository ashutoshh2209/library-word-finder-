"""SQLAlchemy 2.x metadata models (no per-word posting rows stored in SQL)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db import Base

SOURCE_TYPES: tuple[str, ...] = (
    "open_access",
    "public_domain",
    "synthetic_demo",
    "htrc_ef",
    "publisher_local_cli",
    "metadata_only",
)
COVERAGE_TIERS: tuple[str, ...] = (
    "full_index",
    "metadata_only",
    "requested",
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Book(Base):
    """Catalog metadata and license record for a book (never raw book text)."""

    __tablename__ = "books"
    __table_args__ = (
        CheckConstraint(
            "coverage_tier IN ('full_index', 'metadata_only', 'requested')",
            name="ck_books_coverage_tier",
        ),
        CheckConstraint(
            "source_type IN ('open_access', 'public_domain', 'synthetic_demo', "
            "'htrc_ef', 'publisher_local_cli', 'metadata_only')",
            name="ck_books_source_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    isbn13: Mapped[str] = mapped_column(String(13), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    author: Mapped[str] = mapped_column(String(300), nullable=False)
    edition: Mapped[str | None] = mapped_column(String(100), nullable=True)
    total_pages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    license: Mapped[str] = mapped_column(String(100), nullable=False)
    coverage_tier: Mapped[str] = mapped_column(String(20), nullable=False)
    # Relative filename inside INDEX_DIR only (e.g., "9780000000002.idx.json.gz").
    index_blob_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    schema_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    normalizer_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ocr_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )

    chapters: Mapped[list[Chapter]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan",
        order_by="Chapter.order_idx",
    )
    term_summaries: Mapped[list[BookTermSummary]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan",
    )


class Chapter(Base):
    """Table-of-contents chapter range for a cataloged book.

    ``start_page`` and ``end_page`` store integer printed page numbers (the
    book's main Arabic numbering sequence) to keep range queries simple.
    """

    __tablename__ = "chapters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    book_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("books.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    start_page: Mapped[int] = mapped_column(Integer, nullable=False)
    end_page: Mapped[int] = mapped_column(Integer, nullable=False)
    order_idx: Mapped[int] = mapped_column(Integer, nullable=False)

    book: Mapped[Book] = relationship(back_populates="chapters")


class IndexRequest(Base):
    """Aggregated demand count for unindexed ISBN-13 lookups."""

    __tablename__ = "index_requests"
    __table_args__ = (
        CheckConstraint("request_count >= 0", name="ck_index_requests_nonneg"),
    )

    isbn13: Mapped[str] = mapped_column(String(13), primary_key=True)
    request_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )


class BookTermSummary(Base):
    """Book-level term frequency summary (1 row per unique term per book).

    Enables cross-book search without storing per-page posting rows or prose.
    """

    __tablename__ = "book_term_summaries"
    __table_args__ = (
        CheckConstraint("total_hits >= 1", name="ck_term_summary_hits_pos"),
        CheckConstraint("matched_pages >= 1", name="ck_term_summary_pages_pos"),
    )

    book_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("books.id", ondelete="CASCADE"),
        primary_key=True,
    )
    term: Mapped[str] = mapped_column(String(128), primary_key=True, index=True)
    total_hits: Mapped[int] = mapped_column(Integer, nullable=False)
    matched_pages: Mapped[int] = mapped_column(Integer, nullable=False)

    book: Mapped[Book] = relationship(back_populates="term_summaries")
