# ADR 0001: Frequency-Only Non-Consumptive Index Format

- **Status:** Accepted
- **Related files:** [docs/INDEX_CONTRACT.md](../INDEX_CONTRACT.md), [indexer/build_index.py](../../indexer/build_index.py), [indexer/adapters/htrc_ef.py](../../indexer/adapters/htrc_ef.py)

## Context
"Ctrl+F for physical books" needs to show *which* printed pages contain a query term and *how frequently*, without redistributing copyrighted prose or letting clients reconstruct the book text.

## Decision
Store strictly normalized term → sorted `[page_idx, count]` frequency pairs alongside `page_labels`, `page_hashes`, and `page_token_counts`. Enforce this contract on every write and verification path via `validate_index_payload`, rejecting unexpected keys, strings, or extra elements inside posting lists.

## Alternatives Considered
- **Positional inverted index (`[page_idx, [offset1, offset2, ...]]`):** Enables exact phrase search, **but** allows near-verbatim text reconstruction if downloaded to clients.
- **Short text snippets per hit:** Improves preview UX, **but** stores readable copyrighted excerpts and breaks the non-consumptive guarantee.

## Consequences
- **Positive:** Safe to cache immutably in browser IndexedDB (`Cache-Control: immutable`) and CDN edges; dramatically smaller blobs.
- **Trade-off:** No client-side phrase search. If phrase search is added in v2+, it must execute server-side behind strict rate limits.
