import { useEffect, useMemo, useState } from "react";
import { fetchBookIndex } from "../lib/api";
import { compareBookQuery } from "../lib/compare";
import type { BookIndexPayload, BookSummary } from "../types";
import { DensityBar } from "./DensityBar";
import { AlertCircleIcon, SearchIcon } from "./Graphics";

interface BookCompareViewProps {
  books: BookSummary[];
}

export function BookCompareView({ books }: BookCompareViewProps) {
  const indexedBooks = useMemo(
    () => books.filter((b) => b.coverage_tier === "full_index"),
    [books],
  );
  const [isbnA, setIsbnA] = useState(indexedBooks[0]?.isbn13 ?? "");
  const [isbnB, setIsbnB] = useState(indexedBooks[1]?.isbn13 ?? indexedBooks[0]?.isbn13 ?? "");
  const [query, setQuery] = useState("");
  const [indexes, setIndexes] = useState<Record<string, BookIndexPayload>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    const targets = [isbnA, isbnB].filter(Boolean);
    for (const isbn of targets) {
      if (indexes[isbn]) {
        continue;
      }
      void fetchBookIndex(isbn)
        .then((res) => {
          if (res.status === "ok") {
            setIndexes((prev) => ({ ...prev, [isbn]: res.index }));
            setErrors((prev) => {
              const next = { ...prev };
              delete next[isbn];
              return next;
            });
          } else {
            setErrors((prev) => ({ ...prev, [isbn]: `Index unavailable (${res.status}).` }));
          }
        })
        .catch((err) => {
          setErrors((prev) => ({
            ...prev,
            [isbn]: err instanceof Error ? err.message : "Failed to load index.",
          }));
        });
    }
  }, [isbnA, isbnB, indexes]);

  const metaA = indexedBooks.find((b) => b.isbn13 === isbnA);
  const metaB = indexedBooks.find((b) => b.isbn13 === isbnB);
  const cmpA = useMemo(
    () => (indexes[isbnA] ? compareBookQuery(indexes[isbnA], query) : null),
    [indexes, isbnA, query],
  );
  const cmpB = useMemo(
    () => (indexes[isbnB] ? compareBookQuery(indexes[isbnB], query) : null),
    [indexes, isbnB, query],
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.05rem" }}>
      <section className="panel">
        <div className="section-header" style={{ marginBottom: "0.75rem" }}>
          <h3>Compare Two Editions</h3>
          <span className="shelf-count">{indexedBooks.length} indexed available</span>
        </div>

        <div className="compare-selectors">
          <label className="compare-field">
            <span className="lookup-label">Edition A</span>
            <select
              className="compare-select"
              value={isbnA}
              onChange={(e) => setIsbnA(e.target.value)}
            >
              {indexedBooks.map((b) => (
                <option key={b.isbn13} value={b.isbn13}>
                  {b.title} ({b.isbn13})
                </option>
              ))}
            </select>
          </label>
          <label className="compare-field">
            <span className="lookup-label">Edition B</span>
            <select
              className="compare-select"
              value={isbnB}
              onChange={(e) => setIsbnB(e.target.value)}
            >
              {indexedBooks.map((b) => (
                <option key={b.isbn13} value={b.isbn13}>
                  {b.title} ({b.isbn13})
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="input-frame search-frame" style={{ marginTop: "0.85rem" }}>
          <span style={{ color: "var(--text-muted)", display: "inline-flex" }} aria-hidden="true">
            <SearchIcon />
          </span>
          <input
            type="search"
            autoComplete="off"
            aria-label="Shared comparison query"
            placeholder="Compare a shared term (e.g., algorithm, consensus)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </section>

      <div className="compare-grid">
        {[
          { key: "A", isbn: isbnA, meta: metaA, cmp: cmpA },
          { key: "B", isbn: isbnB, meta: metaB, cmp: cmpB },
        ].map(({ key, isbn, meta, cmp }) => (
          <section key={`${key}-${isbn}`} className="panel" style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
            <div>
              <div className="book-card-badges" style={{ marginBottom: "0.35rem" }}>
                <span className="badge badge-full">Edition {key}</span>
                {meta && <span className="badge badge-license">{meta.license}</span>}
              </div>
              <h4 style={{ margin: 0, fontFamily: "var(--font-serif)", fontSize: "1.1rem" }}>
                {meta?.title ?? isbn}
              </h4>
            </div>

            {errors[isbn] && (
              <div className="alert-banner alert-error" role="alert">
                <AlertCircleIcon />
                <span>{errors[isbn]}</span>
              </div>
            )}

            {!errors[isbn] && !cmp && (
              <p className="hint-muted" style={{ margin: 0 }}>Loading index&hellip;</p>
            )}

            {cmp && query.trim().length > 0 && (
              <>
                <div className="kpi-grid">
                  <div className="kpi-card">
                    <div className="kpi-label">Hits</div>
                    <div className="kpi-value">{cmp.result.totalOccurrences}</div>
                  </div>
                  <div className="kpi-card kpi-secondary">
                    <div className="kpi-label">Pages</div>
                    <div className="kpi-value">{cmp.result.matchedPagesCount}</div>
                    <div className="kpi-sub">{cmp.pageCoveragePct.toFixed(0)}% of book</div>
                  </div>
                  <div className="kpi-card kpi-amber">
                    <div className="kpi-label">Avg/p</div>
                    <div className="kpi-value">{cmp.hitsPerPage.toFixed(2)}</div>
                  </div>
                </div>
                <DensityBar
                  totalPages={indexes[isbn].total_pages}
                  pageLabels={indexes[isbn].page_labels}
                  hits={cmp.result.hits}
                  highlightedPageIdx={null}
                  onSelectPage={() => {}}
                />
              </>
            )}

            {cmp && query.trim().length === 0 && (
              <p className="hint-muted" style={{ margin: 0 }}>
                Enter a shared term above to compare distributions across both editions.
              </p>
            )}
          </section>
        ))}
      </div>
    </div>
  );
}
