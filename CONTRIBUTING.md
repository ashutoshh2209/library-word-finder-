# Contributing to PageIndex

Thank you for helping improve **PageIndex** ("Ctrl+F for physical books"). Because this project enforces a strict **non-consumptive** index contract, please review the rules below before opening a pull request.

## Local Setup

### Python (`indexer/` & `backend/`)
```bash
python3 -m venv .venv          # Windows: py -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r indexer/requirements.txt -r backend/requirements.txt
```

### Frontend (`frontend/`)
```bash
cd frontend
npm ci
```

## Running Tests & Quality Checks

```bash
# Python indexer & backend tests
pytest -v indexer/tests backend/tests

# Catalog & index integrity checks
python scripts/check_catalog.py

# Frontend typecheck, unit/parity tests, and production build
cd frontend
npx tsc --noEmit
npm test
npm run build
```

## Keeping Python & TypeScript Normalization Aligned

Query-time normalization in [frontend/src/lib/normalize.ts](frontend/src/lib/normalize.ts) must match index-time normalization in [indexer/normalize.py](indexer/normalize.py) identically.

Whenever you change stopwords, protected tokens, punctuation rules, or stemming:
1. Bump `NORMALIZER_VERSION` in **both** `indexer/normalize.py` and `frontend/src/lib/normalize.ts`.
2. Update [shared/norm_test_cases.json](shared/norm_test_cases.json) using actual Python `snowballstemmer` output.
3. Confirm both `pytest -v indexer/tests/test_normalize.py` and `npm test` (inside `frontend/`) pass with zero mismatches.

## Legal & Open-Access Book Submissions

- **Never** commit raw PDFs (`*.pdf`), local databases (`*.db`), `.env` files, or secrets.
- Every catalog entry added to [data/catalog.json](data/catalog.json) must carry a verified `license` (e.g., `CC-BY-4.0`, `CC-BY-NC-4.0`, `CC0-1.0`, `public_domain`) and attribution metadata.
- Verify every generated `.idx.json.gz` blob with `python -m indexer verify <path>` so only `[page_idx, count]` frequency pairs exist (no prose snippets or word positions).
- See [docs/INDEX_CONTRACT.md](docs/INDEX_CONTRACT.md) and [SECURITY.md](SECURITY.md) for contract and trust-boundary details.

## Branch & Commit Conventions

- Branch off `main` using descriptive names (e.g., `feat/...`, `fix/...`, `docs/...`).
- Write atomic [Conventional Commits](https://www.conventionalcommits.org/): `feat(scope): ...`, `fix(scope): ...`, `test(scope): ...`, `perf(scope): ...`, `docs(scope): ...`, `chore(scope): ...`.
- Run all relevant tests before opening a PR using [.github/PULL_REQUEST_TEMPLATE.md](.github/PULL_REQUEST_TEMPLATE.md).
