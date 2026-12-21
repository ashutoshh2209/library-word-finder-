# Changelog

All notable changes to **PageIndex (Physical Book Word Finder)** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] — Unreleased (Hardening & Polish Pass Complete on `feat/v1-hardening-and-polish`)

### Added
- **Hardening, UX Polish & Tooling (`feat/v1-hardening-and-polish`):**
  - `indexer/__main__.py`: added `python -m indexer verify <index_path>` validating schema, non-consumptive invariants, and ISBN-13 checksum without dumping vocabulary, plus `--json` output mode on `inspect`, `scan`, and `verify`.
  - `backend/app/middleware.py`: added `RequestContextMiddleware` attaching correlation `X-Request-ID`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and safe structured JSON logs omitting client IPs and query strings.
  - `backend/app/main.py`: extended `GET /api/books` with `q`, `sort` (`title` | `pages` | `recent`), `limit`, `offset`, and `X-Total-Count` header (preserving array JSON shape), and added `GET /api/stats` respecting `COMMERCIAL_MODE`.
  - `scripts/check_catalog.py`: catalog integrity verifier checking JSON shape, ISBN-13 checksums, duplicates, enum values, license flags, path traversal, and local `.idx.json.gz` blobs.
  - `scripts/plot_benchmarks.py`: dependency-free stdlib SVG chart generator producing `docs/assets/benchmark-chart.svg` from `docs/benchmarks.csv` (embedded in `README.md`).
  - `frontend/`: URL deep-link state sync (`src/lib/urlState.ts`), `/` and `Escape` keyboard shortcuts, Copy link button, per-ISBN recent queries (capped at 6), formula-safe count-only CSV/JSON hit export (`src/lib/exportHits.ts`), collapsible index metadata & cache panel (`clearIndexCache()`), React `ErrorBoundary`, offline status banner, skip-to-content link, `sr-only` live hit announcements, and focus return when closing `BarcodeScanner`.
  - `frontend/vite.config.ts`: isolated `react-vendor` (`67.88 kB` gz) and `stemmer` (`36.26 kB` gz) chunks alongside lazy `BarcodeScanner` (`125.97 kB` gz), bringing main app code to `17.21 kB` gz with zero Vite chunk-size warnings.
  - Expanded test suites: `indexer/tests/test_edge_cases.py`, `indexer/tests/test_cli_verify.py`, `backend/tests/test_middleware.py`, `backend/tests/test_catalog_api.py`, `backend/tests/test_check_catalog.py`, `backend/tests/test_hardening.py`, `frontend/src/lib/urlState.test.ts`, `frontend/src/lib/exportAndRecent.test.ts`, and `frontend/src/components/Graphics.test.ts`.
  - Governance & repo templates: `CONTRIBUTING.md`, `.github/PULL_REQUEST_TEMPLATE.md`, and `.github/ISSUE_TEMPLATE/{bug_report,feature_request}.md`.
- **Editorial Reading Room / Midnight Archive Visual System (`frontend/`):**
  - Dual light/dark themes (`localStorage["pageindex-theme"]` + `prefers-color-scheme`) with WCAG AA contrast verified across all checked pairs, tactile inline SVG paper grain, custom SVG brand/hero/state illustrations (`Graphics.tsx`), cloth-bound book shelf cards, viewfinder barcode overlay, and fanned book-edge `DensityBar`.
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
