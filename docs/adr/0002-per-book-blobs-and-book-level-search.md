# ADR 0002: Per-Book Immutable Blobs & Book-Level Term Summaries

- **Status:** Accepted
- **Related files:** [backend/app/models.py](../../backend/app/models.py), [backend/app/main.py](../../backend/app/main.py), [backend/scripts/seed.py](../../backend/scripts/seed.py)

## Context
PageIndex needs both fast single-book search (all matching pages for a chosen edition) and lightweight cross-book search (`GET /api/search?q=...`) without requiring a dedicated search cluster (Typesense/Meilisearch/OpenSearch) in v1.

## Decision
- Keep **per-page postings** exclusively inside immutable per-book `.idx.json.gz` blobs served with SHA-256 `ETag` / `304 Not Modified`.
- Add `BookTermSummary` (`book_term_summaries`) storing **exactly 1 row per unique term per book** (`book_id`, `term`, `total_hits`, `matched_pages`) so SQL powers `GET /api/search` cleanly for small-to-medium catalogs while staying orders of magnitude smaller than per-page posting rows.

## Alternatives Considered
- **One SQL row per `(book_id, term, page_idx)`:** Simple queries, **but** explodes to hundreds of millions of rows on large catalogs with heavy B-tree/vacuum overhead for read-only data.
- **Download every book blob to the browser:** Zero backend work, **but** unusable on mobile networks once catalogs grow past a handful of books.
- **Mandatory Typesense/OpenSearch in v1:** Best cross-book scaling, **but** adds persistent RAM and ops complexity unsuitable for free-tier portfolio deploys.

## Consequences
- **Positive:** Single-book reads remain CDN-cacheable and sub-millisecond in IndexedDB; cross-book search works immediately in SQLite/PostgreSQL with zero extra services.
- **Trade-off:** Multi-thousand-book catalogs should still migrate `GET /api/search` to a dedicated search engine (Typesense/Meilisearch/OpenSearch).
