# PageIndex — Physical Book Word Finder

Non-consumptive **"Ctrl+F for physical books"**: scan an ISBN-13 barcode or pick a cataloged edition, then search normalized word counts and exact printed page labels directly in your browser — without storing or serving book prose.

**Stack:** Python 3.14 · PyMuPDF · Snowball Stemmer · FastAPI · SQLAlchemy 2.x · SQLite/PostgreSQL · React 19 · Vite 8 · TypeScript · `@zxing/browser` · Docker Compose · GitHub Actions

> **Demo & Screenshots:** _Live demo URL placeholder — deploy via Docker Compose or your preferred host._ Add screenshots or a short mobile scan GIF under `docs/assets/`.

## Problem & Approach

Physical textbooks and reference books have no `Ctrl+F`, and back-of-book indexes only cover a small fraction of terms. Every published book already carries an **ISBN-13 EAN-13 barcode** on its back cover (or a QR sticker on a library copy), which maps straight to an edition's immutable, **non-consumptive** inverted index:

- **Stores:** normalized term → sorted `[page_idx, count]` posting lists, printed `page_labels`, per-page token counts, and short content hashes (`page_hashes`).
- **Never stores:** raw sentences, readable snippets, character offsets, bounding boxes, or word-position arrays that could reconstruct the text.

## Key Features (v1)

- **Streaming PDF Indexer CLI (`indexer/`):**
  - `python -m indexer inspect <pdf>` summarizes page count, Roman/Arabic `page_labels`, and likely-scanned pages without printing book text.
  - `python -m indexer scan <pdf> --isbn <isbn13> --out <dir>` runs two-pass repeating header/footer stripping, `NFKC` ligature cleanup, line-end de-hyphenation, Snowball English stemming, payload schema validation, and deterministic gzip output (`mtime=0`).
- **Metadata & Index API (`backend/`):**
  - `GET /api/health` — DB connectivity check, indexed book count, and `normalizer_version`.
  - `GET /api/books` — catalog list with optional `?coverage_tier=full_index|metadata_only|requested`.
  - `GET /api/books/{isbn13}` — metadata, ordered chapter ranges, `commercial_allowed`, `index_url`, and `request_count` (`404` with current count when valid but unindexed; `400` on invalid checksum; `403` when restricted in `COMMERCIAL_MODE`).
  - `GET /api/books/{isbn13}/index` — serves pre-gzipped `.idx.json.gz` with `Content-Encoding: gzip`, SHA-256 `ETag` / `304 Not Modified`, `Cache-Control: public, max-age=31536000, immutable`, version headers, and path-traversal guards.
  - `POST /api/books/{isbn13}/request` — atomic request counter with per-IP sliding-window rate limiting (`429` + `Retry-After`).
- **Mobile-First PWA (`frontend/`):**
  - Zero-login catalog shelf, live ISBN-13 checksum validation, and lazy-loaded cross-browser barcode/QR scanner (`@zxing/browser`) with manual fallback.
  - IndexedDB index caching (in-memory fallback in restricted contexts) using `ETag` / `If-None-Match`.
  - Client-side `AND`/`OR` multi-term search, sorting by frequency / page order / density, interactive SVG distribution heatmap, optional chapter grouping, and stopped-word feedback.
  - Exact Python ↔ TypeScript normalization parity locked by [shared/norm_test_cases.json](shared/norm_test_cases.json).
- **License Gating (`COMMERCIAL_MODE`):** Token-based default-deny filter hiding/blocking `NC` and unknown licenses when `COMMERCIAL_MODE=true`.

## Architecture

```mermaid
flowchart LR
    PDF["Source PDF (local only)"] --> IDX["indexer/ CLI"]
    IDX --> BLOB[".idx.json.gz"]
    BLOB --> API["FastAPI backend/"]
    DB[("SQLite / PostgreSQL (metadata only)")] <--> API
    API -- "gzip + ETag / 304" --> PWA["React + TS PWA (IndexedDB)"]
    PWA --> SRCH["Instant local search (counts & pages)"]
```

- Index JSON specification: [docs/INDEX_CONTRACT.md](docs/INDEX_CONTRACT.md)
- Full design & scaling trade-offs: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Measured Benchmarks

Generated directly by running `python scripts/benchmark.py --synthetic` against the real `indexer.build_index.scan_pdf_to_index` pipeline (see [docs/benchmarks.csv](docs/benchmarks.csv)). No real PDFs are currently present in `data/raw/`, so only `synthetic_benchmark` rows are shown below (`real_pdf` rows appear separately when `--input-dir data/raw` is run with local PDFs).

| Label | Source Kind | Pages | Raw PDF | Index JSON | Index Gzip | `compression_ratio` (`JSON/gz`) | Unique Terms | Total Tokens | Elapsed |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `synthetic-50p` | `synthetic_benchmark` | 50 | 147,214 B | 52,911 B | 9,351 B | 5.66× | 239 | 11,200 | 0.304 s |
| `synthetic-150p` | `synthetic_benchmark` | 150 | 441,558 B | 162,878 B | 27,628 B | 5.90× | 239 | 33,600 | 0.884 s |
| `synthetic-300p` | `synthetic_benchmark` | 300 | 884,021 B | 338,493 B | 58,419 B | 5.79× | 239 | 67,200 | 1.778 s |

> **Formula & Caveats:** `compression_ratio` is defined as `uncompressed_json_bytes / gzipped_bytes` (measuring index JSON compressibility, **not** `raw_pdf_bytes / gzipped_bytes`). Synthetic benchmark PDFs are generated with a fixed ~240-stem vocabulary (`239` unique terms) and vector text only (no embedded images or heavy subsetted fonts). Real published books — especially image-heavy PDFs — have much larger raw PDF sizes and wider vocabularies, so both `raw_pdf_bytes` and index compression ratios will differ.

![Measured raw PDF size versus gzipped non-consumptive index size](docs/assets/benchmark-chart.svg)

## Quickstart

### Option A: Docker Compose (One-Command Stack)

```bash
docker compose up --build
```

- Frontend PWA (Nginx proxy to `/api`): `http://localhost:8080`
- Backend health check: `http://localhost:8000/api/health`
- Interactive OpenAPI docs: `http://localhost:8000/docs`

Demo books (`CC-BY-4.0`, `CC-BY-NC-4.0`, and one `metadata_only` entry) are seeded idempotently on backend startup when `SEED_DEMO=true`. Set `COMMERCIAL_MODE=true` to see license filtering in action.

### Option B: Local Development

On Windows PowerShell (use `python3` / `source .venv/bin/activate` on macOS/Linux):

```powershell
# 1. Create venv & install Python dependencies
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r indexer\requirements.txt -r backend\requirements.txt

# 2. Seed synthetic demo books & start FastAPI
.\.venv\Scripts\python.exe -m backend.scripts.seed --demo
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000

# 3. In a second terminal, install & start the Vite dev server
Set-Location frontend
npm ci
npm run dev
```

Open `http://localhost:5173` (Vite proxies `/api` to `http://127.0.0.1:8000`).

### Option C: Standalone Indexer CLI

```powershell
# Inspect page labels & detect likely-scanned pages (no prose dumped)
.\.venv\Scripts\python.exe -m indexer inspect path\to\book.pdf

# Build a deterministic non-consumptive .idx.json.gz index
.\.venv\Scripts\python.exe -m indexer scan path\to\book.pdf --isbn 9780306406157 --out data\indexes
```

## Testing & Quality

```powershell
# Python byte-compile & test suite (indexer + backend)
.\.venv\Scripts\python.exe -m compileall indexer backend scripts
.\.venv\Scripts\pytest.exe -v indexer/tests backend/tests

# Frontend typecheck, Vitest parity/unit tests, and production build
Set-Location frontend
npx tsc --noEmit
npm test
npm run build
```

GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs Python checks, frontend checks, and `docker compose config` + `docker compose build` on pushes to `main` and pull requests.

## Repository Layout

```text
.
├── indexer/           # PyMuPDF streaming extractor, 2-pass cleaner, normalizer, CLI & tests
├── backend/           # FastAPI app, SQLAlchemy 2.x models, license gate, seed script & tests
├── frontend/          # Vite + React + TS PWA, ZXing barcode scanner, IndexedDB cache & Vitest
├── shared/            # norm_test_cases.json parity vectors shared by Python & TypeScript
├── scripts/           # Reproducible benchmark runner (outputs docs/benchmarks.csv)
├── data/              # Metadata-only catalog.json (raw PDFs & .gz blobs are git-ignored)
├── docs/              # INDEX_CONTRACT.md, ARCHITECTURE.md, benchmarks.csv
├── .github/workflows/ # CI pipeline
└── docker-compose.yml # Local backend + Nginx frontend stack
```

## Roadmap

- Sandboxed OCR pipeline for scanned PDFs with per-page checkpoints
- Cross-book library search (Typesense / Meilisearch / OpenSearch)
- Delta + varint posting-list encoding for larger catalogs
- Shared Redis-backed rate limiting & Alembic database migrations

## License

No `LICENSE` file has been added yet — pick a license (e.g., MIT or Apache-2.0) before publishing externally.
