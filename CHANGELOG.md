# Changelog

All notable changes to **PageIndex (Physical Book Word Finder)** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] — Unreleased (Ready to Tag After Live Deploy & `LICENSE`)

### Added
- **Streaming PDF Indexer CLI (`indexer/`):**
  - `python -m indexer inspect <pdf>` summarizes page counts, embedded Roman/Arabic `page_labels`, and likely-scanned page indices without printing raw book text.
  - `python -m indexer scan <pdf> --isbn <isbn13> --out <dir>` runs PyMuPDF streaming extraction, two-pass repeating header/footer band stripping, bare page-number removal, Unicode `NFKC` ligature cleanup, line-end de-hyphenation, Snowball English stemming (`snowballstemmer 3.2.1`), ISBN-13 checksum validation, strict schema validation, and deterministic gzip output (`mtime=0`).
  - Canonical non-consumptive format documented in `docs/INDEX_CONTRACT.md` (strictly `[page_idx, count]` frequency pairs — no prose, snippets, bounding boxes, or word positions).
- **FastAPI Metadata & Index Service (`backend/`):**
  - SQLAlchemy 2.x models (`Book`, `Chapter`, `IndexRequest`) defaulting to SQLite and swappable to PostgreSQL via `DATABASE_URL` (with `postgres://` / `postgresql://` → `postgresql+psycopg://` normalization, `psycopg[binary]==3.3.10`, and `pool_pre_ping=True`).
  - Endpoints: `GET /api/health`, `GET /api/books` (with `?coverage_tier=` filtering), `GET /api/books/{isbn13}`, `GET /api/books/{isbn13}/index` (pre-gzipped blob serving with SHA-256 `ETag` / `304 Not Modified`, `Cache-Control: public, max-age=31536000, immutable`, `X-Index-Schema-Version`, `X-Normalizer-Version`, and path-traversal guard), and atomic `POST /api/books/{isbn13}/request` with single-process sliding-window rate limiting (`429` + `Retry-After`).
  - Token-based default-deny `COMMERCIAL_MODE` license gate (`is_license_commercial_allowed`).
  - Idempotent `python -m backend.scripts.seed --demo` loader producing 3 clearly marked `synthetic_demo` catalog entries (`CC-BY-4.0`, `CC-BY-NC-4.0`, and `metadata_only`).
- **Mobile-First PWA Frontend (`frontend/`):**
  - Vite 8 + React 19 + TypeScript app with PWA manifest/icon, catalog shelf, live ISBN-13 validation, and lazy-loaded cross-browser barcode/QR scanner (`@zxing/browser`, separate `126.17 kB` gzip chunk) with explicit HTTPS/permission errors and manual fallback.
  - Client-side `AND`/`OR` multi-term search, frequency / page-order / density sorting, accessible SVG distribution heatmap (binned up to 120 bars), optional chapter grouping, ignored-stopword pills, and IndexedDB caching (in-memory fallback) with `ETag` / `If-None-Match`.
  - Exact Python ↔ TypeScript normalization parity via `snowball-stemmers@0.6.0` verified against all 18 vectors in `shared/norm_test_cases.json`.
- **Operations, CI & Documentation:**
  - `docker-compose.yml` (non-root backend `:8000` + Nginx frontend `:8080` with `gzip off;` on `/api/`), `.dockerignore`, `.gitattributes` (LF shell entrypoints), `render.yaml`, `frontend/wrangler.jsonc`, and `.github/workflows/ci.yml` (`python-tests`, `frontend-checks`, `docker-config-check`).
  - `scripts/benchmark.py` (`docs/benchmarks.csv`), stdlib-only `scripts/verify_live.py`, `docs/ARCHITECTURE.md`, `docs/DEPLOYMENT.md`, `docs/RELEASE_CHECKLIST.md`, `docs/assets/RECORDING_GUIDE.md`, `SECURITY.md`, and `README.md`.

### Measured Benchmark Highlights (`docs/benchmarks.csv`, synthetic text-only PDFs)
- `50 pages` (`11,200` tokens, `239` unique stems): `147,214 B` PDF → `52,911 B` JSON → **`9,351 B` gzip** (`5.66×` JSON/gz) in `0.304 s`.
- `150 pages` (`33,600` tokens, `239` unique stems): `441,558 B` PDF → `162,878 B` JSON → **`27,628 B` gzip** (`5.90×` JSON/gz) in `0.884 s`.
- `300 pages` (`67,200` tokens, `239` unique stems): `884,021 B` PDF → `338,493 B` JSON → **`58,419 B` gzip** (`5.79×` JSON/gz) in `1.778 s`.

*(Synthetic benchmark PDFs use a fixed ~240-stem vocabulary with no embedded images; real published books will vary.)*

### Verification Baseline
- Python: `80 passed` (`pytest indexer/tests backend/tests`), `pip check` clean.
- Frontend: `33 passed` (Vitest, including 18/18 shared normalization vectors), `tsc --noEmit` clean, `vite build` clean, `npm audit --omit=dev` `0` vulnerabilities.

### Known v1 Limitations
- No OCR pipeline yet (`ocr_version: "none"`; likely-scanned pages are flagged by character count).
- Single-process in-memory rate limiter (`SlidingWindowRateLimiter`) resets on restart and is not shared across workers.
- No automatic cold-start retry loop in the frontend `fetch` layer (manual **Retry** button provided).
- `LICENSE`, `SECURITY.md` contact email, live demo URL, and `docs/assets/` screenshots/GIF remain operator placeholders prior to tagging.
- Container build verification was not run locally (Docker unavailable on the dev host); validated via GitHub Actions `docker-config-check`.

### v2 Roadmap
- Sandboxed Tesseract/OCR worker queue with per-page checkpoints for scanned PDFs.
- Cross-book library search (Typesense / Meilisearch / OpenSearch).
- Delta + varint posting-list encoding and object-storage/CDN blob hosting.
- Shared Redis-backed rate limiting and Alembic database migrations.
