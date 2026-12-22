"""Pydantic v2 request/response schemas for the FastAPI catalog API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

CoverageTier = Literal["full_index", "metadata_only", "requested"]
BookSort = Literal["title", "pages", "recent"]


class HealthResponse(BaseModel):
    status: str
    commercial_mode: bool
    books_indexed: int
    normalizer_version: str


class CatalogStatsResponse(BaseModel):
    commercial_mode: bool
    total_books: int
    by_coverage_tier: dict[str, int]
    by_license: dict[str, int]
    commercial_allowed_count: int
    total_missing_requests: int


class ChapterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    start_page: int
    end_page: int
    order_idx: int


class BookSummaryOut(BaseModel):
    isbn13: str
    title: str
    author: str
    edition: str | None = None
    total_pages: int | None = None
    source_type: str
    license: str
    coverage_tier: str
    commercial_allowed: bool
    index_url: str | None = None


class BookDetailOut(BookSummaryOut):
    schema_version: str | None = None
    normalizer_version: str | None = None
    ocr_version: str | None = None
    chapters: list[ChapterOut]
    request_count: int


class BookNotIndexedError(BaseModel):
    error: str = "book_not_indexed"
    isbn13: str
    request_count: int


class IndexRequestResponse(BaseModel):
    isbn13: str
    request_count: int
    status: str = "recorded"


class CrossBookHitOut(BaseModel):
    isbn13: str
    title: str
    author: str
    edition: str | None = None
    license: str
    total_hits: int
    matched_pages: int
    matched_terms: list[str]
    index_url: str


class CrossBookSearchResponse(BaseModel):
    query: str
    normalized_terms: list[str]
    mode: Literal["all", "any"]
    total_matches: int
    results: list[CrossBookHitOut]
