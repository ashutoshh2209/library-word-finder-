# Deployment Guide (Free-Tier HTTPS Stack)

Camera barcode scanning (`getUserMedia`) requires **HTTPS** on mobile browsers. This guide deploys:
- **Backend:** FastAPI + Docker on [Render](https://render.com) (`render.yaml`)
- **Frontend:** Static PWA on [Cloudflare Workers Static Assets](https://developers.cloudflare.com/workers/static-assets/) (`frontend/wrangler.jsonc`)
- **Database (optional persistent):** Managed PostgreSQL (e.g., Neon)

## 1. Choose a Database (Optional Persistent Metadata)

If `DATABASE_URL` is left pointing to local container SQLite (`sqlite:////app/data/catalog.db`), the app still boots cleanly with `SEED_DEMO=true` — however, **Render Free web services have no persistent local disk**, so `index_requests` vote counts reset on every restart/redeploy.

| Provider (Free Tier) | Behavior & Trade-off |
| --- | --- |
| **Neon Free Postgres** | Scales to zero after ~5 min idle; wakes automatically on connect (`pool_pre_ping=True` in `backend/app/db.py` handles dropped idle connections). |
| **Supabase Free Postgres** | Pauses after ~7 days of inactivity; requires manual resume in dashboard. |
| **Render Free Postgres** | Expires and is deleted after 30 days. |

`backend/app/db.py` normalizes legacy `postgres://` and `postgresql://` URLs to `postgresql+psycopg://` automatically using `psycopg[binary]==3.3.10`.

## 2. Deploy the Backend on Render

1. Push this repository to GitHub.
2. In Render, choose **New → Blueprint** and select this repo (`render.yaml` at the repo root is detected automatically).
3. Fill in the prompted environment variables (`sync: false` in `render.yaml`):
   - `DATABASE_URL`: your Neon (or other Postgres) connection string with `?sslmode=require`, or `sqlite:////app/data/catalog.db` for ephemeral demo-only mode.
   - `ALLOWED_ORIGINS`: set temporarily to `http://localhost:5173`, then update to your exact Cloudflare HTTPS origin (e.g., `https://pageindex-word-finder.<account>.workers.dev`) once Step 3 finishes. Do **not** use `*`.
4. Optional toggles:
   - `COMMERCIAL_MODE`: `"false"` (default) shows all demo books including `CC-BY-NC-4.0`. Set `"true"` to enforce the default-deny commercial license allowlist.
   - `SEED_DEMO`: `"true"` runs `python -m backend.scripts.seed --demo` idempotently on startup.
5. Wait for the health check (`GET /api/health`) to turn green. Note: Render Free web services **spin down after ~15 min idle** (~1 min cold start on the next request).

### Note on `--proxy-headers`
`backend/entrypoint.sh` starts Uvicorn with `--port "${PORT:-8000}" --proxy-headers` (without `--forwarded-allow-ips="*"`), which honors dynamic platform ports and loopback proxy headers without blindly trusting arbitrary client-spoofed `X-Forwarded-For` headers.

## 3. Deploy the Frontend on Cloudflare Workers Static Assets

1. Rename `"name"` in [frontend/wrangler.jsonc](../frontend/wrangler.jsonc) if desired.
2. Build with `VITE_API_BASE_URL` set to your deployed Render HTTPS URL (**no trailing slash**):

   ```bash
   cd frontend
   npm ci
   VITE_API_BASE_URL="https://pageindex-api.onrender.com" npm run build
   npx wrangler deploy
   ```

   *(On Windows PowerShell: `$env:VITE_API_BASE_URL="https://pageindex-api.onrender.com"; npm run build; npx wrangler deploy`.)*
3. Note the deployed `https://<name>.<account>.workers.dev` URL.
4. Back in Render, set `ALLOWED_ORIGINS` to that exact `https://...` origin (comma-separated if adding a custom domain) and redeploy.

## 4. Verify the Live Deployment

Run the stdlib-only smoke verifier (no extra packages needed):

```bash
python scripts/verify_live.py \
  --api-url https://pageindex-api.onrender.com \
  --frontend-url https://pageindex-word-finder.<account>.workers.dev \
  --origin https://pageindex-word-finder.<account>.workers.dev
```

Pass `--test-write` only when you intentionally want to increment `request_count` on `--unindexed-isbn` (default `9780201633610`).

## 5. Mobile HTTPS Barcode Verification

1. Open the deployed `https://...workers.dev` URL on an iOS Safari or Android Chrome phone.
2. Confirm the PWA prompt / icon loads from `/manifest.webmanifest`.
3. Tap **Scan Barcode / QR**, allow camera permission, and scan a real book's EAN-13 barcode (or a QR code containing `?isbn=978...`).
4. Confirm camera light turns off immediately after detection or closing the modal, and test **Enter ISBN-13 manually instead** as the fallback path.

## 6. Indexing Real Open-Access (`CC BY 4.0`) Textbooks Locally

Never commit raw PDFs to Git (`data/raw/*.pdf` and `data/indexes/*.gz` are git-ignored):

```powershell
# 1. Inspect page labels & check for scanned pages (no book text printed)
.\.venv\Scripts\python.exe -m indexer inspect data\raw\my-open-textbook.pdf

# 2. Generate deterministic non-consumptive .idx.json.gz
.\.venv\Scripts\python.exe -m indexer scan data\raw\my-open-textbook.pdf `
  --isbn 978XXXXXXXXXX `
  --out data\indexes `
  --source-type open_access `
  --license CC-BY-4.0

# 3. Record attribution metadata (title, author, license, chapters, index_blob_path)
#    in data/catalog.json, then run python -m backend.scripts.seed

# 4. Append real benchmark measurements (sanitized labels, no PDFs committed)
.\.venv\Scripts\python.exe scripts/benchmark.py --synthetic --input-dir data/raw
```
