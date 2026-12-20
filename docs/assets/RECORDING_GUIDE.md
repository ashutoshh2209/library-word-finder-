# Demo GIF & Screenshot Recording Guide

Use this guide to capture clean, reproducible visuals for `README.md` with no raw book prose.

## Prerequisites
- Seed demo data and run the local stack (or deployed HTTPS URL):
  - Backend: `.\.venv\Scripts\python.exe -m backend.scripts.seed --demo` then `uvicorn backend.app.main:app --port 8000`
  - Frontend: `npm run dev` in `frontend/` → `http://localhost:5173`
- Window crop: **~960×720** (desktop) or **390×844** (mobile viewport via DevTools for `mobile-fallback.png`). Hide browser bookmarks bar and notifications.

## 10–15 Second Demo GIF Storyboard (`docs/assets/demo.gif`)

Target: **10–15 seconds**, **10–12 fps**, **≤ 5 MB** (optimize with `ffmpeg` or `gifski`).

| Time | Action | Expected On-Screen State |
| --- | --- | --- |
| `0–2s` | Show **Catalog Shelf** | 3 seeded demo cards (`CC-BY-4.0`, `CC-BY-NC-4.0`, `Metadata only`) + ISBN lookup bar. |
| `2–4s` | Click **Synthetic Demo: Foundations of Algorithms** (`9780306406157`) | Book search view opens showing `Counts & pages only`, `6 pages`, empty search input. |
| `4–7s` | Type `algorithm graph` | Live token pills (`algorithm`, `graph`), KPI strip (`Total hits: 4`, `Matched pages: 2` on `p. ii` and `p. 4` in `All` mode), SVG density bar lights up. |
| `7–9s` | Click **Any** match toggle | Expands to `6` total hits across `4` pages (`p. ii`, `p. 1`, `p. 2`, `p. 4`). |
| `9–11s` | Toggle **Group by chapter** | Shows `Front matter / Unmapped` (`p. ii`) plus chapter headings (`Introduction`, `Graph Traversal`, `Dynamic Programming`). |
| `11–14s` | Click **← Back to shelf**, click **Try unindexed sample: 9780201633610**, click **Request this book** | `404` fallback state renders, then confirmation banner shows incremented `request_count`. |

## Screenshots to Capture

| Filename | Viewport | What to Show |
| --- | --- | --- |
| `docs/assets/shelf-view.png` | Desktop (~960px wide) | Header (`Counts & pages only`), ISBN-13 input + Scan Barcode/QR button, and 3-card catalog shelf. |
| `docs/assets/search-density.png` | Desktop (~960px wide) | `9780306406157` searching `algorithm graph` (`Any` mode, `Group by chapter` enabled) showing KPIs, density heatmap, and page labels (`p. ii`, `p. 1`, `p. 2`, `p. 4`). |
| `docs/assets/mobile-fallback.png` | Mobile (~390px wide) | Unindexed ISBN `9780201633610` fallback view after tapping **Request this book** (confirmation banner visible). |

## Ready-to-Uncomment `README.md` Snippets

Once saved under `docs/assets/`, paste into the **Demo & Screenshots** section of `README.md`:

```markdown
![PageIndex demo — shelf lookup, multi-term search, density heatmap, and unindexed book request](docs/assets/demo.gif)

| Shelf & ISBN Lookup | Search & Density Bar | Mobile Request Fallback |
| :---: | :---: | :---: |
| ![Catalog shelf view](docs/assets/shelf-view.png) | ![Search results and density bar](docs/assets/search-density.png) | ![Mobile unindexed request fallback](docs/assets/mobile-fallback.png) |
```
