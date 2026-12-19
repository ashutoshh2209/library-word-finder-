"""Reproducible indexer benchmark runner producing docs/benchmarks.csv.

Usage:
    python scripts/benchmark.py --synthetic
    python scripts/benchmark.py --synthetic --input-dir data/raw --out docs/benchmarks.csv
"""

from __future__ import annotations

import argparse
import csv
import random
import re
import sys
import tempfile
from pathlib import Path

import pymupdf

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from indexer.build_index import scan_pdf_to_index

CSV_COLUMNS = [
    "label",
    "source_kind",
    "total_pages",
    "raw_pdf_bytes",
    "uncompressed_json_bytes",
    "gzipped_bytes",
    "compression_ratio",
    "unique_terms",
    "total_tokens",
    "elapsed_seconds",
]

_VOCAB = [
    "algorithm", "algorithms", "graph", "graphs", "traversal", "memory", "virtual",
    "paging", "cache", "caching", "latency", "throughput", "concurrency", "thread",
    "threads", "multithreaded", "scheduler", "scheduling", "deadlock", "mutex",
    "atomic", "vector", "matrix", "compression", "index", "inverted", "posting",
    "token", "stemming", "normalizer", "checksum", "hash", "packet", "routing",
    "protocol", "network", "socket", "buffer", "stream", "pipeline", "compiler",
    "parser", "syntax", "semantic", "optimize", "optimizing", "optimization",
    "storage", "durable", "replica", "replication", "consensus", "leader",
    "election", "snapshot", "journal", "recovery", "partition", "consistency",
    "query", "planner", "executor", "cardinality", "histogram", "bloom", "filter",
    "tree", "balanced", "heap", "priority", "queue", "stack", "pointer", "offset",
    "aligned", "benchmark", "profile", "sampling", "entropy", "binary", "encoding",
    "unicode", "ligature", "hyphen", "efficient", "flow", "office", "database",
    "schema", "migration", "constraint", "foreign", "primary", "isolation",
    "serializable", "checkpoint", "transaction", "rollback", "commit", "archive",
    "library", "catalog", "edition", "chapter", "footnote", "appendix", "glossary",
    "system", "architecture", "module", "interface", "contract", "client", "server",
    "browser", "offline", "worker", "manifest", "scanner", "barcode", "camera",
    "distributed", "cluster", "shard", "sharding", "coordinator", "timeout",
    "backoff", "retry", "circuit", "breaker", "telemetry", "metric", "counter",
    "gauge", "trace", "span", "header", "footer", "margin", "column", "layout",
    "density", "frequency", "distribution", "heatmap", "precision", "recall",
    "ranking", "scoring", "window", "sliding", "limiter", "quota", "license",
    "public", "domain", "commercial", "policy", "audit", "privacy", "retention",
    "zero", "immutable", "version", "deterministic", "reproducible", "hardware",
    "kernel", "syscall", "descriptor", "inode", "block", "extent", "sector",
    "controller", "channel", "queueing", "bandwidth", "overhead", "amortized",
    "asymptotic", "logarithmic", "linear", "quadratic", "exponential", "bound",
    "invariant", "proof", "lemma", "theorem", "corollary", "example", "exercise",
    "summary", "reference", "notation", "symbol", "variable", "constant", "state",
    "transition", "automaton", "closure", "recursion", "iteration", "dynamic",
    "programming", "greedy", "heuristic", "approximation", "randomized", "parallel",
    "vectorized", "register", "pipeline", "branch", "predictor", "prefetch",
    "tlb", "segment", "frame", "swap", "thrashing", "locality", "temporal",
    "spatial", "coherence", "invalidation", "writeback", "journaled", "checksum",
    "parity", "erasure", "stripe", "mirror", "failover", "heartbeat", "quorum",
    "term", "epoch", "lease", "fence", "monotonic", "clock", "logical", "causal",
    "vector", "happens", "before", "linearizable", "eventual", "read", "write",
]

_STOPWORDS_FILLER = ["the", "and", "of", "in", "to", "for", "with", "that", "from", "on", "is", "are"]
_ROMAN = ["i", "ii", "iii", "iv", "v", "vi"]


def _make_paragraph(rng: random.Random, word_count: int) -> str:
    words: list[str] = []
    for idx in range(word_count):
        if idx > 0 and idx % 4 == 0:
            words.append(rng.choice(_STOPWORDS_FILLER))
        else:
            words.append(rng.choice(_VOCAB))
    # Wrap into ~78-char lines and inject occasional line-end hyphenation.
    lines: list[str] = []
    current: list[str] = []
    current_len = 0
    for w in words:
        if current_len + len(w) + 1 > 78 and current:
            lines.append(" ".join(current))
            current = [w]
            current_len = len(w)
        else:
            current.append(w)
            current_len += len(w) + 1
    if current:
        lines.append(" ".join(current))
    if len(lines) >= 2:
        lines[0] = lines[0] + " multi-"
        lines[1] = "threaded " + lines[1]
    return "\n".join(lines)


def _generate_synthetic_pdf(path: Path, total_pages: int, seed: int) -> Path:
    rng = random.Random(seed)
    front_matter = 4 if total_pages >= 10 else 0
    doc = pymupdf.open()

    for page_idx in range(total_pages):
        page = doc.new_page(width=612, height=792)
        chapter_no = (page_idx // 25) + 1
        page.insert_text((72, 42), f"Chapter {chapter_no}: Systems Engineering", fontsize=10)

        y = 95
        for _ in range(4):
            para = _make_paragraph(rng, 72)
            page.insert_text((72, y), para, fontsize=9.5)
            y += 145

        if page_idx < front_matter:
            footer = _ROMAN[page_idx]
        else:
            footer = str(page_idx - front_matter + 1)
        page.insert_text((300, 756), footer, fontsize=10)

    if front_matter > 0:
        doc.set_page_labels(
            [
                {"startpage": 0, "prefix": "", "style": "r", "firstpagenum": 1},
                {"startpage": front_matter, "prefix": "", "style": "D", "firstpagenum": 1},
            ]
        )
    doc.save(path, deflate=True)
    doc.close()
    return path


def _sanitize_label(stem: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", stem.strip()).strip("-").lower()
    return cleaned[:48] or "real-pdf"


def _row_from_stats(label: str, source_kind: str, stats) -> dict[str, object]:
    return {
        "label": label,
        "source_kind": source_kind,
        "total_pages": stats.total_pages,
        "raw_pdf_bytes": stats.raw_pdf_bytes,
        "uncompressed_json_bytes": stats.uncompressed_json_bytes,
        "gzipped_bytes": stats.gzipped_bytes,
        "compression_ratio": f"{stats.compression_ratio:.2f}",
        "unique_terms": stats.unique_terms,
        "total_tokens": stats.total_tokens,
        "elapsed_seconds": f"{stats.elapsed_seconds:.3f}",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run reproducible non-consumptive indexing benchmarks.",
    )
    parser.add_argument(
        "--synthetic",
        action="store_true",
        help="Generate and benchmark synthetic 50, 150, and 300-page PDFs in a temp dir.",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=None,
        help="Optional directory containing local PDFs to benchmark (e.g., data/raw).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "docs" / "benchmarks.csv",
        help="Output CSV path (default: docs/benchmarks.csv).",
    )
    args = parser.parse_args(argv)

    if not args.synthetic and args.input_dir is None:
        parser.error("Specify --synthetic and/or --input-dir.")

    rows: list[dict[str, object]] = []

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        out_idx_dir = tmp / "indexes"

        if args.synthetic:
            for pages, seed in ((50, 42), (150, 43), (300, 44)):
                pdf_path = _generate_synthetic_pdf(
                    tmp / f"synthetic_{pages}p.pdf",
                    total_pages=pages,
                    seed=seed,
                )
                stats = scan_pdf_to_index(
                    pdf_path=pdf_path,
                    isbn13=f"97800000{pages:05d}",
                    output_dir=out_idx_dir,
                    source_type="synthetic_demo",
                    license_name="CC0-1.0",
                    skip_isbn_check=True,
                )
                rows.append(
                    _row_from_stats(
                        label=f"synthetic-{pages}p",
                        source_kind="synthetic_benchmark",
                        stats=stats,
                    )
                )

        if args.input_dir is not None and args.input_dir.is_dir():
            for idx, pdf_path in enumerate(sorted(args.input_dir.glob("*.pdf")), start=1):
                stats = scan_pdf_to_index(
                    pdf_path=pdf_path,
                    isbn13=f"97899999{idx:05d}",
                    output_dir=out_idx_dir,
                    source_type="open_access",
                    license_name="CC-BY-4.0",
                    skip_isbn_check=True,
                )
                rows.append(
                    _row_from_stats(
                        label=_sanitize_label(f"real-{idx}-{pdf_path.stem}"),
                        source_kind="real_pdf",
                        stats=stats,
                    )
                )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} benchmark row(s) to {args.out}")
    for row in rows:
        print(
            f"  {row['label']} ({row['source_kind']}): "
            f"{row['total_pages']}p | pdf={row['raw_pdf_bytes']} B | "
            f"json={row['uncompressed_json_bytes']} B | gz={row['gzipped_bytes']} B | "
            f"ratio={row['compression_ratio']}x | terms={row['unique_terms']} | "
            f"tokens={row['total_tokens']} | time={row['elapsed_seconds']}s"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
