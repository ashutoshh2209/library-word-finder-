# ADR 0003: Optional Binary Delta-Gap Codec (`.idx.bin`)

- **Status:** Accepted (`.idx.json.gz` remains the default wire format)
- **Related files:** [indexer/codec.py](../../indexer/codec.py), [scripts/bench_codecs.py](../../scripts/bench_codecs.py), [docs/codec_benchmarks.csv](../codec_benchmarks.csv)

## Context
Sorted `[page_idx, count]` JSON arrays repeat punctuation (`[`, `,`, `]`) on every posting. We wanted to measure how much space a compact binary codec (`BIX1` header + unsigned LEB128 varint delta-encoded `page_idx` gaps) saves versus `.idx.json.gz` and what it costs in decode latency.

## Measured Comparison (`docs/codec_benchmarks.csv`, synthetic text-only PDFs)

| Label | `json` | `json.gz` | `bin` | `bin.gz` | Decode `json.gz` | Decode `bin` | Decode `bin.gz` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `synthetic-50p` | 52,911 B | 9,351 B | 17,909 B | **6,593 B** | **0.915 ms** | 3.809 ms | 3.978 ms |
| `synthetic-150p` | 162,878 B | 27,628 B | 49,322 B | **15,649 B** | **3.187 ms** | 11.530 ms | 11.468 ms |
| `synthetic-300p` | 338,493 B | 58,419 B | 96,722 B | **28,837 B** | **6.015 ms** | 23.719 ms | 23.946 ms |

## Decision
Keep **`.idx.json.gz`** as the default API/frontend format for v1/v1.1 compatibility, and ship **`.idx.bin`** as an opt-in CLI format (`python -m indexer scan --format bin`, supported by `verify`).

## Alternatives Considered
- **Replace `.idx.json.gz` immediately with `.idx.bin`:** Cuts gzipped transfer size by ~51% on 300 pages (`58,419 B` → `28,837 B`), **but** breaks native browser `response.json()` parsing and adds a TypeScript binary decoder to maintain.
- **Keep JSON only:** Zero extra code, **but** misses a clear compression benchmark and future mobile-bandwidth optimization path.

## Consequences
- **Positive:** Validated lossless codec ready for v2 CDN bandwidth savings (`bin.gz` is ~2.03× smaller than `json.gz` on 300p); honest benchmarks show why pure-Python LEB128 decodes ~4× slower than CPython's C-backed `json.loads`.
- **Trade-off:** Browser clients would need a matching TypeScript/WASM decoder before switching the HTTP endpoint to `.idx.bin.gz`.
