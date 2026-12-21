## Summary
<!-- Briefly describe what changed and why. -->

## Related Issue
<!-- e.g., Closes #12 -->

## Checklist
- [ ] Changes stay strictly scoped and use Conventional Commit style.
- [ ] **Non-consumptive contract preserved** (`docs/INDEX_CONTRACT.md`): no raw book prose, snippets, or word-position arrays stored, logged, or returned.
- [ ] **No forbidden artifacts committed**: no `*.pdf`, `*.db`, `.env`, secrets, or `dist/` files.
- [ ] If normalization changed, `NORMALIZER_VERSION` and `shared/norm_test_cases.json` are updated in both Python and TypeScript.
- [ ] If catalog metadata was added, the edition's `license` and ISBN-13 are verified (`python scripts/check_catalog.py`).
- [ ] Relevant verification passed locally:
  - [ ] `pytest -v indexer/tests backend/tests`
  - [ ] `npm test && npx tsc --noEmit && npm run build` (in `frontend/`)
