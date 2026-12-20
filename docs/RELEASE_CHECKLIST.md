# v1.0.0 Release Checklist

Complete these manual steps before publishing and tagging `v1.0.0`:

- [ ] **Pick and commit a `LICENSE`** (e.g., MIT or Apache-2.0) intentionally at the repo root.
- [ ] **Deploy backend & frontend** following [DEPLOYMENT.md](DEPLOYMENT.md) and confirm `scripts/verify_live.py` passes all checks against the live HTTPS URLs.
- [ ] **Verify mobile HTTPS scanning** on a physical phone (iOS Safari and/or Android Chrome), confirming camera teardown on detect/close.
- [ ] **Record a 10–15s demo GIF / screenshots** showing shelf → barcode or ISBN lookup → instant search + density bar, saved under `docs/assets/`.
- [ ] **Update `README.md`** with the live demo URL and embedded screenshot/GIF links.
- [ ] **Replace contact placeholder** in [SECURITY.md](../SECURITY.md) (and enable GitHub Private Vulnerability Reporting).
- [ ] **Check GitHub Actions CI** is green across `python-tests`, `frontend-checks`, and `docker-config-check`.
- [ ] **Add GitHub repo topics** (e.g., `python`, `fastapi`, `react`, `typescript`, `pymupdf`, `pwa`, `search-engine`, `isbn`, `non-consumptive`).
- [ ] **Tag the release:** `git tag -a v1.0.0 -m "v1.0.0 — initial portfolio release"` and push the tag.
