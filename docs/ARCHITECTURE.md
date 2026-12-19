# Architecture & Engineering Trade-offs

PageIndex is a **non-consumptive physical book word-search engine** ("Ctrl+F for physical books"). This document explains how the system separates ingestion, serving, and search — and documents the key engineering, scaling, security, and licensing trade-offs between **v1** (implemented in this repo) and **v2+** (future production scale-out).

## Core Idea & Data Separation

The architecture intentionally isolates three concerns so raw book text never enters the database, API responses, or browser:

1. **Local one-time ingestion (`indexer/`):** Streams PDFs page by page with PyMuPDF, runs a two-pass header/footer stripper, normalizes text with Unicode `NFKC` + Snowball English stemming, aggregates per-page term frequencies `[page_idx, count]`, validates the contract, and writes deterministic gzipped JSON (`.idx.json.gz`). Source PDFs are not committed or retained by the server.
2. **Stateless immutable index serving (`backend/`):** FastAPI serves book metadata, chapters, licensing gates, and missing-book request counts from SQL (SQLite by default, PostgreSQL-compatible via `DATABASE_URL`). Pre-gzipped `.idx.json.gz` blobs are served directly from disk with SHA-256 `ETag`, `304 Not Modified`, `Cache-Control: public, max-age=31536000, immutable`, and path-traversal protection.
3. **Client-side query execution (`frontend/`):** The React + TypeScript PWA looks up books via shelf browse, manual ISBN-13 entry, or cross-browser JS/WASM barcode/QR scanning (`@zxing/browser`), caches downloaded index payloads in IndexedDB (with an in-memory fallback), normalizes user queries using the exact same rules and Snowball stemmer as Python (verified via `shared/norm_test_cases.json`), and computes hits, densities, sorting, and chapter grouping locally.

## Runtime Flow

```mermaid
flowchart LR
    subgraph Local["1. Local Ingestion (offline)"]
        PDF["Source PDF (never committed)"] --> EXT["indexer/extract.py (PyMuPDF stream)"]
        EXT --> CLN["indexer/clean.py (2-pass band strip)"]
        CLN --> NRM["indexer/normalize.py (NFKC + Snowball)"]
        NRM --> BLD["indexer/build_index.py"]
        BLD --> GZ[".idx.json.gz (immutable blob)"]
    end

    subgraph Server["2. Serving Layer (FastAPI + SQL)"]
        GZ --> FS["INDEX_DIR on disk / volume"]
        SEED["backend/scripts/seed.py"] --> DB["SQLite / PostgreSQL (metadata only)"]
        API["FastAPI backend"] <--> DB
        API --> FS
    end

    subgraph Client["3. Browser PWA (React + TS)"]
        SCAN["ISBN-13 input / ZXing scanner"] --> API
        API -- "Content-Encoding: gzip + ETag" --> IDB["IndexedDB cache"]
        IDB --> SRCH["src/lib/search.ts (local query)"]
        UI["Density bar + page labels"] <-- SRCH
    end
```

## Built in v1 vs. Deferred to v2+

| Capability | Built in v1 | Deferred to v2+ |
| --- | --- | --- |
| PDF extraction & cleaning | Streaming PyMuPDF blocks, 2-pass header/footer band stripping, bare page number dropping, `NFKC` ligatures, line-end de-hyphenation | Multi-column layout reconstruction, footnote demotion, table-cell handling |
| OCR for scanned books | Likely-scanned page detection (`char_count < 20`), `ocr_version: "none"` | Sandboxed Tesseract/OCR worker queue with per-page checkpoints |
| Index storage | Pre-gzipped `.idx.json.gz` per book (`[page_idx, count]`), deterministic `mtime=0` | Object storage (S3/R2) + CDN, delta/varint-encoded posting lists |
| Metadata & demand tracking | SQLAlchemy 2.x (`Book`, `Chapter`, `IndexRequest`), SQLite default / PostgreSQL-ready | Alembic migrations, full bibliographic enrichment, admin moderation workflow |
| Query execution | Client-side single-book `AND`/`OR`, sort by frequency/page/density, chapter grouping | Cross-book library search (Typesense / Meilisearch / OpenSearch) |
| Rate limiting | Single-process in-memory sliding window (`SlidingWindowRateLimiter`) | Shared Redis-backed limiter or API gateway rate limiting |
| License gating | Token-based default-deny `COMMERCIAL_MODE` allowlist | Per-tenant entitlements and publisher-signed ingestion verification |
| Barcode scanning | Lazy-loaded `@zxing/browser` (EAN-13 + QR) + manual ISBN-13 fallback | Offline service-worker asset precaching & background sync |

## Key Engineering & Scaling Trade-offs

### 1. Non-Consumptive Design & Positional-Index Risk
v1 deliberately stores **bag-of-words frequencies per page** (`terms[stem] = [[page_idx, count], ...]`) with no prose, snippets, bounding boxes, or word positions. A positional index (storing every word's ordinal offset on every page) enables exact phrase search, **but** allows reconstructing the original book verbatim with high accuracy if leaked or queried exhaustively. If phrase search is ever added in v2+, it must stay behind strictly rate-limited server-side endpoints rather than shipping downloadable client blobs.

### 2. Storage Scaling: SQL Rows vs. Immutable Blobs
Storing one SQL row per `(book_id, term, page_idx)` posting explodes rapidly: a 10,000-book catalog averaging ~20,000 unique term-page pairs per book produces **~200M rows**, inflating B-tree indexes, vacuum overhead, and backup cost — even though a book's index is read-only after creation. Keeping SQL strictly for metadata (`books`, `chapters`, `index_requests`) and storing each book's inverted index as one immutable gzipped blob keeps database size tiny and turns reads into CDN-cacheable static fetches. In v2+, page indices inside posting lists can be delta-encoded (`[p0, p1-p0, ...]`) and varint-packed for further size reduction.

### 3. Single-Book vs. Cross-Book Search
Single-book "Ctrl+F" runs entirely in the browser with sub-millisecond latency once cached in IndexedDB, requiring zero search-server RAM per user. By contrast, cross-book search ("which books in this library mention `linearizable`?") cannot download thousands of blobs to a phone; that requires a server-side search engine (e.g., Typesense, Meilisearch, or OpenSearch) where cluster RAM scales roughly with active corpus size and facet indexes.

### 4. Index Versioning & Zero-Retention Tension
Every index stamps `schema_version`, `normalizer_version`, `ocr_version`, and per-page `page_hashes` (16-hex SHA-256 of cleaned body text). Both backend headers (`X-Index-Schema-Version`, `X-Normalizer-Version`) and the frontend UI surface mismatches if `index.normalizer_version !== NORMALIZER_VERSION`.

There is an inherent **engineering tension** with zero-retention: once source PDFs are discarded after indexing, upgrading the stemmer, stopword list, inline-hyphen rule, or OCR engine **cannot automatically re-index old books** — only a new authorized ingestion pass can produce updated blobs. Freezing normalization rules behind versioned test vectors (`shared/norm_test_cases.json`) mitigates silent query drift.

### 5. PDF Parsing & Mobile Constraints
Real-world PDFs introduce edge cases handled incrementally across milestones:
- **Reading order & headers/footers:** PyMuPDF block sorting handles single-column text cleanly; two-pass band signature detection strips repeating running headers (including varying page numbers and alternating odd/even titles) without buffering full document text in RAM.
- **Ligatures & hyphenation:** `unicodedata.normalize("NFKC", ...)` collapses `ﬁ`, `ﬂ`, `ﬃ`, etc. Line-end hyphens (`multi-\nthreaded`) rejoin in `clean.py`, while inline hyphens (`client-server`) split deterministically in both Python and TypeScript `normalize.ts`.
- **Printed page labels:** Roman-numeral front matter (`i`, `ii`) and restarted Arabic numbering (`1`, `2`, ...) are stored in `page_labels`, indexed by 0-based PDF `page_idx`. Reprints and international editions can shift page numbers even under similar titles, so the ISBN-13 identifies the specific edition.
- **Barcode scanning on iOS & Android:** Native `BarcodeDetector` is unavailable on iOS Safari. Lazy-loading `@zxing/browser` (cross-browser JS/WASM) with explicit camera-track teardown and an instant manual ISBN-13 fallback ensures consistent mobile behavior without bloating the initial bundle.

### 6. Security & Operational Hardening for Production
Before running publicly at scale, add these hardening layers beyond v1:
- **Untrusted PDF ingestion:** Guard against decompression bombs and malformed XRef tables with strict page count, file size, wall-clock timeout, and memory caps inside ephemeral containers.
- **Disposable OCR workers:** Run Tesseract/OCR jobs inside isolated, network-disabled worker sandboxes fed by an async queue with per-page checkpoints.
- **Rate limiting:** Move `SlidingWindowRateLimiter` out of process memory into Redis or an API gateway so limits hold across multiple workers and restarts.
- **Spoofed local-CLI indexes:** Validate uploaded/contributed `.idx.json.gz` payloads strictly with `validate_index_payload`, verify publisher/library signing keys for provenance, and reject non-matching schemas or unexpected fields.
- **Nginx & CORS invariants:** Disable proxy double-compression on `/api/` (`gzip off;`) so `Content-Encoding: gzip`, `ETag`, `Cache-Control`, `Vary`, and `X-*` headers pass through intact.

### 7. License Gating & Copyright Posture
`backend/app/config.py` implements `is_license_commercial_allowed()` using normalized token matching (splitting on `-`, `_`, whitespace, `/`) with a **default-deny** policy when `COMMERCIAL_MODE=true`:
- **Allowed:** `public domain` / `public_domain`, `cc0` (e.g., `CC0-1.0`), `cc-by` (e.g., `CC-BY-4.0`, `CC-BY-SA-4.0`, `CC-BY-ND-4.0`), and `publisher_agreement`.
- **Blocked:** anything containing standalone token `nc` (e.g., `CC-BY-NC-4.0`, `CC-BY-NC-SA-4.0`, `CC-BY-NC-ND-4.0`) and any unknown/unverified license string.

Copyright law varies substantially across jurisdictions (for example, U.S. fair-use analysis for non-consumptive indexing differs from statutory exceptions such as India's Section 52 provisions for private study and non-commercial libraries). From an engineering standpoint, zero-retention non-consumptive storage, license gating, and keeping raw PDFs out of git reduce risk, **but do not constitute blanket legal immunity**. *(Engineering context only, not legal advice.)*
