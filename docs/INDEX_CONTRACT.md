# Index Contract (`.idx.json`)

This document defines the canonical, **non-consumptive** JSON index format shared between the Python indexer (`indexer/`), backend (`backend/`), and future TypeScript frontend (`frontend/`).

Files conforming to this contract are saved as `.idx.json` (and typically gzip-compressed as `.idx.json.gz` under `data/indexes/`, which are git-ignored).

## Non-Consumptive Design Goal

The index supports "Ctrl+F for physical books" (finding *which* pages contain a term and *how often*) **without** storing or allowing reconstruction of the book's prose.

Accordingly, an index MUST NOT contain:
- Raw text, sentences, snippets, or paragraphs
- Character offsets, bounding boxes, or word positions/sequences
- Phrase/n-gram tables that could reconstruct text order

## Example Payload

```json
{
  "schema_version": "1.0",
  "normalizer_version": "1.0.0",
  "ocr_version": "none",
  "isbn13": "9780000000000",
  "source_type": "open_access",
  "license": "CC-BY-4.0",
  "total_pages": 320,
  "page_labels": ["i", "ii", "1", "2", "3"],
  "page_hashes": ["a1b2c3d4", "e5f6g7h8"],
  "page_token_counts": [42, 18, 285, 310, 294],
  "terms": {
    "algorithm": [[2, 4], [4, 1]],
    "graph": [[3, 6], [4, 2]]
  }
}
```

## Field Specification

| Field | Type | Required | Description & Constraints |
| --- | --- | --- | --- |
| `schema_version` | `string` | Yes | Format version of this `.idx.json` schema (currently `"1.0"`). Bump on structural changes. |
| `normalizer_version` | `string` | Yes | Semantic version of the text normalization pipeline (lowercasing, tokenization, stemming, header/footer stripping, etc.). Bump whenever normalization output changes so clients know whether an index must be rebuilt or query normalization must match. |
| `ocr_version` | `string` | Yes | OCR engine/version identifier used to extract text, or `"none"` for born-digital PDFs with embedded text layers. |
| `isbn13` | `string` | Yes | 13-digit ISBN identifier string without hyphens (e.g., `"9780000000000"`). |
| `source_type` | `string` | Yes | Provenance category of the source PDF (e.g., `"open_access"`, `"public_domain"`, `"publisher_licensed"`). |
| `license` | `string` | Yes | License identifier covering the source work (e.g., `"CC-BY-4.0"`, `"PDM-1.0"`). |
| `total_pages` | `integer` | Yes | Total number of physical PDF pages (`>= 0`). |
| `page_labels` | `string[]` | Yes | Display labels indexed by 0-based PDF page index (e.g., `"i"`, `"ii"`, `"1"`, `"2"`). For a complete index, length equals `total_pages`. |
| `page_hashes` | `string[]` | Yes | Short content hashes indexed by 0-based PDF page index for deduplication/change detection and edition verification. For a complete index, length equals `total_pages`. |
| `page_token_counts` | `integer[]` | Yes | Total normalized token count per page (`>= 0`), indexed by 0-based PDF page index (usable for TF-IDF / BM25 scoring). For a complete index, length equals `total_pages`. |
| `terms` | `Record<string, [number, number][]>` | Yes | Inverted index mapping each normalized term string to a posting list of `[page_index, count]` pairs. |

> **Note:** The example payload above shows truncated arrays (`page_labels`, `page_hashes`, `page_token_counts`) for readability. In production `.idx.json` files, all three arrays MUST have length equal to `total_pages`.

## Posting List Rules

Each entry under `terms[term]` is an array of 2-element integer arrays `[page_index, count]`:

- `page_index`: 0-based index into `page_labels`, `page_hashes`, and `page_token_counts` (`0 <= page_index < total_pages`).
- `count`: Occurrence count of `term` on that page (`count >= 1`).
- Posting lists MUST be sorted in strictly ascending order of `page_index` (at most one entry per `(term, page_index)` pair).
- Keys in `terms` should be normalized consistently with `normalizer_version` (and may be emitted in sorted lexicographical order for deterministic output and better gzip compression).

## Compatibility & Evolution

- Consumers (backend and TypeScript frontend) should check `schema_version` before parsing and reject unsupported major versions.
- Queries must be normalized using rules compatible with `normalizer_version` to avoid silent recall mismatches.
- Any future optional metadata fields should be added only in a backward-compatible way and documented here before implementation.
