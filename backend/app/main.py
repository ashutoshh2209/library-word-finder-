"""FastAPI backend serving book metadata, pre-gzipped indexes, and request counts."""

from __future__ import annotations

import hashlib
import io
from collections import Counter
from collections.abc import AsyncIterator, Generator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath

from typing import Literal

import segno
from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from backend.app.config import Settings, is_license_commercial_allowed
from backend.app.db import create_session_factory, get_engine, init_db
from backend.app.middleware import RequestContextMiddleware
from backend.app.models import Book, BookTermSummary, IndexRequest
from backend.app.rate_limit import SlidingWindowRateLimiter
from backend.app.schemas import (
    BookDetailOut,
    BookSort,
    BookSummaryOut,
    CatalogStatsResponse,
    ChapterOut,
    CoverageTier,
    CrossBookHitOut,
    CrossBookSearchResponse,
    HealthResponse,
    IndexRequestResponse,
)
from indexer.build_index import validate_isbn13
from indexer.normalize import NORMALIZER_VERSION, normalize_query

IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"


def _resolve_safe_blob_path(index_dir: Path, blob_name: str) -> Path | None:
    """Resolve ``blob_name`` inside ``index_dir``, returning ``None`` on traversal attempts."""
    if not blob_name or "\x00" in blob_name:
        return None
    if Path(blob_name).is_absolute() or PureWindowsPath(blob_name).is_absolute():
        return None
    if blob_name.startswith(("/", "\\")):
        return None

    root = index_dir.resolve()
    try:
        candidate = (root / blob_name).resolve()
    except OSError:
        return None

    if not candidate.is_relative_to(root):
        return None
    return candidate


def _etag_matches(if_none_match: str | None, current_etag: str) -> bool:
    """Return True if an ``If-None-Match`` header matches ``current_etag``."""
    if not if_none_match:
        return False
    for raw_tag in if_none_match.split(","):
        tag = raw_tag.strip()
        if tag == "*":
            return True
        if tag.startswith("W/"):
            tag = tag[2:].strip()
        if tag == current_etag:
            return True
    return False


def _book_index_url(book: Book, commercial_mode: bool, commercial_allowed: bool) -> str | None:
    if book.coverage_tier != "full_index" or not book.index_blob_path:
        return None
    if commercial_mode and not commercial_allowed:
        return None
    return f"/api/books/{book.isbn13}/index"


def _record_index_request(db: Session, isbn13: str) -> int:
    """Atomically insert or increment ``index_requests.request_count`` for ``isbn13``."""
    now = datetime.now(timezone.utc)
    dialect = db.bind.dialect.name if db.bind is not None else ""

    if dialect == "sqlite":
        stmt = (
            sqlite_insert(IndexRequest)
            .values(isbn13=isbn13, request_count=1, last_requested_at=now)
            .on_conflict_do_update(
                index_elements=[IndexRequest.isbn13],
                set_={
                    "request_count": IndexRequest.request_count + 1,
                    "last_requested_at": now,
                },
            )
        )
        db.execute(stmt)
        db.commit()
    elif dialect == "postgresql":
        stmt = (
            pg_insert(IndexRequest)
            .values(isbn13=isbn13, request_count=1, last_requested_at=now)
            .on_conflict_do_update(
                index_elements=[IndexRequest.isbn13],
                set_={
                    "request_count": IndexRequest.request_count + 1,
                    "last_requested_at": now,
                },
            )
        )
        db.execute(stmt)
        db.commit()
    else:
        for _ in range(3):
            try:
                existing = db.get(IndexRequest, isbn13)
                if existing is None:
                    db.add(
                        IndexRequest(
                            isbn13=isbn13,
                            request_count=1,
                            last_requested_at=now,
                        )
                    )
                else:
                    existing.request_count += 1
                    existing.last_requested_at = now
                db.commit()
                break
            except IntegrityError:
                db.rollback()

    updated = db.get(IndexRequest, isbn13)
    return updated.request_count if updated is not None else 1


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    active_settings = settings or Settings()
    db_engine = get_engine(active_settings.database_url)
    session_factory = create_session_factory(db_engine)
    rate_limiter = SlidingWindowRateLimiter(
        max_requests=active_settings.request_rate_limit_per_min,
        window_seconds=60.0,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        init_db(db_engine)
        yield
        db_engine.dispose()

    application = FastAPI(
        title="Library Word Finder API",
        version="0.1.0",
        lifespan=lifespan,
    )

    application.state.settings = active_settings
    application.state.engine = db_engine
    application.state.session_factory = session_factory
    application.state.rate_limiter = rate_limiter

    application.add_middleware(RequestContextMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.allowed_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=[
            "ETag",
            "Retry-After",
            "X-Index-Schema-Version",
            "X-Normalizer-Version",
            "X-Request-ID",
            "X-Total-Count",
        ],
    )

    def get_session() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    @application.get("/api/health/live")
    def health_live() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/api/health/ready")
    def health_ready(db: Session = Depends(get_session)) -> Response:
        db_ok = False
        try:
            db.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            db_ok = False

        index_dir_ok = False
        try:
            if active_settings.index_dir.is_dir():
                list(active_settings.index_dir.iterdir())
                index_dir_ok = True
        except OSError:
            index_dir_ok = False

        if not (db_ok and index_dir_ok):
            return JSONResponse(
                status_code=503,
                content={
                    "status": "not_ready",
                    "database": "ok" if db_ok else "unavailable",
                    "index_dir": "ok" if index_dir_ok else "unavailable",
                },
            )
        return JSONResponse(
            status_code=200,
            content={"status": "ok", "database": "ok", "index_dir": "ok"},
        )

    @application.get("/api/health", response_model=HealthResponse)
    def health(db: Session = Depends(get_session)) -> HealthResponse:
        db.execute(text("SELECT 1"))
        books_indexed = (
            db.scalar(
                select(func.count()).select_from(Book).where(Book.coverage_tier == "full_index")
            )
            or 0
        )
        return HealthResponse(
            status="ok",
            commercial_mode=active_settings.commercial_mode,
            books_indexed=int(books_indexed),
            normalizer_version=NORMALIZER_VERSION,
        )

    @application.get("/api/stats", response_model=CatalogStatsResponse)
    def catalog_stats(db: Session = Depends(get_session)) -> CatalogStatsResponse:
        all_books = list(db.scalars(select(Book)).all())
        visible_books = [
            book
            for book in all_books
            if not active_settings.commercial_mode or is_license_commercial_allowed(book.license)
        ]
        tier_counts = Counter(book.coverage_tier for book in visible_books)
        license_counts = Counter(book.license for book in visible_books)
        commercial_allowed_count = sum(
            1 for book in visible_books if is_license_commercial_allowed(book.license)
        )
        total_missing_requests = (
            db.scalar(select(func.coalesce(func.sum(IndexRequest.request_count), 0))) or 0
        )
        return CatalogStatsResponse(
            commercial_mode=active_settings.commercial_mode,
            total_books=len(visible_books),
            by_coverage_tier=dict(sorted(tier_counts.items())),
            by_license=dict(sorted(license_counts.items())),
            commercial_allowed_count=commercial_allowed_count,
            total_missing_requests=int(total_missing_requests),
        )

    @application.get("/api/search", response_model=CrossBookSearchResponse)
    def search_across_books(
        q: str = Query(default="", max_length=200),
        mode: Literal["all", "any"] = Query(default="all"),
        limit: int = Query(default=20, ge=1, le=100),
        db: Session = Depends(get_session),
    ) -> CrossBookSearchResponse:
        normalized_terms = list(dict.fromkeys(normalize_query(q)))
        if not normalized_terms:
            return CrossBookSearchResponse(
                query=q,
                normalized_terms=[],
                mode=mode,
                total_matches=0,
                results=[],
            )

        rows = db.execute(
            select(BookTermSummary, Book)
            .join(Book, BookTermSummary.book_id == Book.id)
            .where(
                BookTermSummary.term.in_(normalized_terms),
                Book.coverage_tier == "full_index",
            )
        ).all()

        agg: dict[int, tuple[Book, dict[str, tuple[int, int]]]] = {}
        for summary, book in rows:
            if active_settings.commercial_mode and not is_license_commercial_allowed(book.license):
                continue
            entry = agg.get(book.id)
            if entry is None:
                entry = (book, {})
                agg[book.id] = entry
            entry[1][summary.term] = (summary.total_hits, summary.matched_pages)

        ranked: list[CrossBookHitOut] = []
        for book, term_map in agg.values():
            if mode == "all" and len(term_map) < len(normalized_terms):
                continue
            total_hits = sum(hits for hits, _pages in term_map.values())
            matched_pages = sum(pages for _hits, pages in term_map.values())
            ranked.append(
                CrossBookHitOut(
                    isbn13=book.isbn13,
                    title=book.title,
                    author=book.author,
                    edition=book.edition,
                    license=book.license,
                    total_hits=total_hits,
                    matched_pages=matched_pages,
                    matched_terms=sorted(term_map.keys()),
                    index_url=f"/api/books/{book.isbn13}/index",
                )
            )

        ranked.sort(key=lambda item: (-item.total_hits, -item.matched_pages, item.title.lower()))
        return CrossBookSearchResponse(
            query=q,
            normalized_terms=normalized_terms,
            mode=mode,
            total_matches=len(ranked),
            results=ranked[:limit],
        )

    @application.get("/api/books", response_model=list[BookSummaryOut])
    def list_books(
        response: Response,
        coverage_tier: CoverageTier | None = Query(default=None),
        q: str | None = Query(default=None, max_length=200),
        sort: BookSort = Query(default="title"),
        limit: int = Query(default=100, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
        db: Session = Depends(get_session),
    ) -> list[BookSummaryOut]:
        stmt = select(Book)
        if coverage_tier is not None:
            stmt = stmt.where(Book.coverage_tier == coverage_tier)

        if sort == "pages":
            stmt = stmt.order_by(Book.total_pages.desc().nullslast(), Book.title.asc())
        elif sort == "recent":
            stmt = stmt.order_by(Book.created_at.desc(), Book.id.desc())
        else:
            stmt = stmt.order_by(Book.title.asc())

        books = list(db.scalars(stmt).all())

        needle = q.strip().lower() if q else ""
        isbn_needle = needle.replace("-", "").replace(" ", "") if needle else ""

        filtered: list[tuple[Book, bool]] = []
        for book in books:
            allowed = is_license_commercial_allowed(book.license)
            if active_settings.commercial_mode and not allowed:
                continue
            if needle:
                in_title = needle in book.title.lower()
                in_author = needle in book.author.lower()
                in_isbn = bool(isbn_needle) and isbn_needle in book.isbn13.lower()
                if not (in_title or in_author or in_isbn):
                    continue
            filtered.append((book, allowed))

        response.headers["X-Total-Count"] = str(len(filtered))
        page = filtered[offset : offset + limit]

        return [
            BookSummaryOut(
                isbn13=book.isbn13,
                title=book.title,
                author=book.author,
                edition=book.edition,
                total_pages=book.total_pages,
                source_type=book.source_type,
                license=book.license,
                coverage_tier=book.coverage_tier,
                commercial_allowed=allowed,
                index_url=_book_index_url(book, active_settings.commercial_mode, allowed),
            )
            for book, allowed in page
        ]

    @application.get("/api/books/{isbn13}", response_model=BookDetailOut)
    def get_book(isbn13: str, db: Session = Depends(get_session)):
        try:
            normalized_isbn = validate_isbn13(isbn13)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"error": "invalid_isbn13", "detail": str(exc)})

        book = db.scalar(
            select(Book).options(selectinload(Book.chapters)).where(Book.isbn13 == normalized_isbn)
        )
        req_row = db.get(IndexRequest, normalized_isbn)
        request_count = req_row.request_count if req_row is not None else 0

        if book is None:
            return JSONResponse(
                status_code=404,
                content={
                    "error": "book_not_indexed",
                    "isbn13": normalized_isbn,
                    "request_count": request_count,
                },
            )

        allowed = is_license_commercial_allowed(book.license)
        if active_settings.commercial_mode and not allowed:
            return JSONResponse(
                status_code=403,
                content={
                    "error": "license_restricted_in_commercial_mode",
                    "isbn13": normalized_isbn,
                },
            )

        return BookDetailOut(
            isbn13=book.isbn13,
            title=book.title,
            author=book.author,
            edition=book.edition,
            total_pages=book.total_pages,
            source_type=book.source_type,
            license=book.license,
            coverage_tier=book.coverage_tier,
            commercial_allowed=allowed,
            index_url=_book_index_url(book, active_settings.commercial_mode, allowed),
            schema_version=book.schema_version,
            normalizer_version=book.normalizer_version,
            ocr_version=book.ocr_version,
            chapters=[ChapterOut.model_validate(ch) for ch in book.chapters],
            request_count=request_count,
        )

    @application.get("/api/books/{isbn13}/index")
    def get_book_index(
        isbn13: str,
        request: Request,
        db: Session = Depends(get_session),
    ) -> Response:
        try:
            normalized_isbn = validate_isbn13(isbn13)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"error": "invalid_isbn13", "detail": str(exc)})

        book = db.scalar(select(Book).where(Book.isbn13 == normalized_isbn))
        if book is None or book.coverage_tier != "full_index" or not book.index_blob_path:
            return JSONResponse(
                status_code=404,
                content={"error": "index_not_available", "isbn13": normalized_isbn},
            )

        allowed = is_license_commercial_allowed(book.license)
        if active_settings.commercial_mode and not allowed:
            return JSONResponse(
                status_code=403,
                content={
                    "error": "license_restricted_in_commercial_mode",
                    "isbn13": normalized_isbn,
                },
            )

        blob_path = _resolve_safe_blob_path(active_settings.index_dir, book.index_blob_path)
        if blob_path is None:
            return JSONResponse(
                status_code=400,
                content={"error": "invalid_index_path", "isbn13": normalized_isbn},
            )

        if not blob_path.is_file():
            return JSONResponse(
                status_code=404,
                content={"error": "index_blob_missing", "isbn13": normalized_isbn},
            )

        gz_bytes = blob_path.read_bytes()
        etag = f'"{hashlib.sha256(gz_bytes).hexdigest()}"'
        base_headers = {
            "Cache-Control": IMMUTABLE_CACHE_CONTROL,
            "ETag": etag,
            "Vary": "Accept-Encoding",
        }
        if book.schema_version:
            base_headers["X-Index-Schema-Version"] = book.schema_version
        if book.normalizer_version:
            base_headers["X-Normalizer-Version"] = book.normalizer_version

        if _etag_matches(request.headers.get("if-none-match"), etag):
            return Response(status_code=304, headers=base_headers)

        headers = {**base_headers, "Content-Encoding": "gzip"}
        return Response(
            content=gz_bytes,
            status_code=200,
            media_type="application/json",
            headers=headers,
        )

    @application.get("/api/books/{isbn13}/qr.svg")
    def get_book_qr_svg(
        isbn13: str,
        db: Session = Depends(get_session),
    ) -> Response:
        try:
            normalized_isbn = validate_isbn13(isbn13)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"error": "invalid_isbn13", "detail": str(exc)})

        book = db.scalar(select(Book).where(Book.isbn13 == normalized_isbn))
        if book is None:
            return JSONResponse(
                status_code=404,
                content={"error": "book_not_found", "isbn13": normalized_isbn},
            )

        allowed = is_license_commercial_allowed(book.license)
        if active_settings.commercial_mode and not allowed:
            return JSONResponse(
                status_code=403,
                content={
                    "error": "license_restricted_in_commercial_mode",
                    "isbn13": normalized_isbn,
                },
            )

        target_url = f"{active_settings.public_app_url_clean}/?isbn={normalized_isbn}"
        qr = segno.make(target_url, error="m")
        buf = io.BytesIO()
        qr.save(
            buf,
            kind="svg",
            xmldecl=False,
            scale=4,
            border=2,
            dark="#1C1917",
            light="#FAF6F0",
            title=target_url,
        )
        return Response(
            content=buf.getvalue(),
            status_code=200,
            media_type="image/svg+xml",
            headers={
                "Cache-Control": "public, max-age=86400",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @application.post("/api/books/{isbn13}/request", response_model=IndexRequestResponse)
    def request_book_index(
        isbn13: str,
        request: Request,
        db: Session = Depends(get_session),
    ):
        client_ip = request.client.host if request.client else "unknown"
        allowed, retry_after = application.state.rate_limiter.allow(client_ip)
        if not allowed:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(retry_after)},
                content={
                    "error": "rate_limit_exceeded",
                    "retry_after": retry_after,
                },
            )

        try:
            normalized_isbn = validate_isbn13(isbn13)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"error": "invalid_isbn13", "detail": str(exc)})

        count = _record_index_request(db, normalized_isbn)
        return IndexRequestResponse(isbn13=normalized_isbn, request_count=count, status="recorded")

    return application


app = create_app()
