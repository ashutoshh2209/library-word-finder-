# Security Policy

## Supported Versions

| Version | Status |
| --- | --- |
| `v1.x` | Portfolio demo — best-effort fixes on `main` |

## Reporting a Vulnerability

Please do **not** open a public issue for security vulnerabilities. Report issues privately via:

- **GitHub Security Advisories:** Use the **Security → Report a vulnerability** tab on this repository.
- **Contact placeholder:** Replace with a direct maintainer email before public release.

Include reproduction steps, affected component (`indexer/`, `backend/`, or `frontend/`), and any relevant configuration flags (e.g., `COMMERCIAL_MODE`).

## Trust Boundaries & Known v1 Limitations

- **Non-consumptive index contract:** `.idx.json.gz` files contain only normalized term frequencies (`[page_idx, count]`), printed page labels, token counts, and short content hashes. `indexer.build_index.validate_index_payload` rejects unexpected keys, strings, or positional arrays in posting lists.
- **Local-only PDF parsing:** The `indexer/` CLI is designed to run locally on trusted/authorized PDFs. Do **not** expose raw PDF upload/parsing directly to untrusted public users without strict file-size/page-count limits, timeouts, memory caps, and ephemeral container/sandbox isolation (PDF decompression bombs and parser CVEs).
- **Path-traversal protection:** `GET /api/books/{isbn13}/index` resolves `index_blob_path` strictly inside `INDEX_DIR` and rejects absolute paths or `..` escapes without leaking server filesystem paths.
- **Rate limiting (v1):** `SlidingWindowRateLimiter` on `POST /api/books/{isbn13}/request` is single-process and in-memory. Multi-worker or public production deployments should enforce rate limiting in Redis or at the API gateway.
- **License enforcement:** `COMMERCIAL_MODE=true` applies a default-deny normalized token allowlist in `backend/app/config.py`. Ensure `COMMERCIAL_MODE` and `ALLOWED_ORIGINS` are explicitly configured for your deployment environment.
