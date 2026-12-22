import { useEffect, useMemo, useRef, useState } from "react";
import { clearIndexCache } from "../lib/cache";
import { downloadTextFile, hitsToCsv, hitsToJson } from "../lib/exportHits";
import { suggestSimilarTerms } from "../lib/fuzzy";
import { NORMALIZER_VERSION } from "../lib/normalize";
import {
  clearRecentSearches,
  getRecentSearches,
  recordRecentSearch,
} from "../lib/recentSearches";
import {
  searchBookIndex,
  type PageHit,
  type SearchMode,
  type SortOrder,
} from "../lib/search";
import type { BookDetail, BookIndexPayload } from "../types";
import { DensityBar } from "./DensityBar";
import {
  AlertCircleIcon,
  NoMatchesArt,
  SearchIcon,
  SealIcon,
} from "./Graphics";

interface BookSearchViewProps {
  book: BookDetail;
  index: BookIndexPayload;
  fromCache: boolean;
  initialQuery?: string;
  initialSort?: SortOrder;
  initialMode?: SearchMode;
  onSearchStateChange?: (q: string, sort: SortOrder, mode: SearchMode) => void;
}

function HitRow({
  hit,
  maxCount,
  showTermBreakdown,
  highlighted,
  registerRef,
}: {
  hit: PageHit;
  maxCount: number;
  showTermBreakdown: boolean;
  highlighted: boolean;
  registerRef: (el: HTMLLIElement | null) => void;
}) {
  const widthPct = maxCount > 0 ? Math.max(5, (hit.count / maxCount) * 100) : 0;
  const densityPct = (hit.density * 100).toFixed(2);

  return (
    <li
      ref={registerRef}
      className={`hit-row${highlighted ? " highlighted" : ""}`}
      data-page-idx={hit.pageIdx}
    >
      <span className="hit-page">p. {hit.pageLabel}</span>
      <div className="hit-bar-area">
        <div className="hit-track" aria-hidden="true">
          <div className="hit-fill" style={{ width: `${widthPct}%` }} />
        </div>
        <div className="hit-meta">
          <span className="tabular">{densityPct}% of page tokens</span>
          {hit.chapterTitle && (
            <span className="hit-chapter-pill">{hit.chapterTitle}</span>
          )}
          {showTermBreakdown && (
            <span className="hit-terms">
              {Object.entries(hit.termCounts)
                .map(([term, c]) => `${term}: ${c}`)
                .join(" · ")}
            </span>
          )}
        </div>
      </div>
      <span className="hit-count" aria-label={`${hit.count} ${hit.count === 1 ? "hit" : "hits"}`}>
        &times;{hit.count}
      </span>
    </li>
  );
}

export function BookSearchView({
  book,
  index,
  fromCache,
  initialQuery = "",
  initialSort = "frequency",
  initialMode = "all",
  onSearchStateChange,
}: BookSearchViewProps) {
  const [query, setQuery] = useState(initialQuery);
  const [mode, setMode] = useState<SearchMode>(initialMode);
  const [sortOrder, setSortOrder] = useState<SortOrder>(initialSort);
  const [groupByChapter, setGroupByChapter] = useState(false);
  const [highlightedPageIdx, setHighlightedPageIdx] = useState<number | null>(null);
  const [copiedLink, setCopiedLink] = useState(false);
  const [recentQueries, setRecentQueries] = useState<string[]>(() =>
    getRecentSearches(book.isbn13),
  );
  const [cacheCleared, setCacheCleared] = useState(false);
  const [qrError, setQrError] = useState(false);
  const rowRefs = useRef<Map<number, HTMLLIElement>>(new Map());

  useEffect(() => {
    setRecentQueries(getRecentSearches(book.isbn13));
    setCacheCleared(false);
    setQrError(false);
  }, [book.isbn13]);

  const apiBase = (
    (typeof import.meta !== "undefined" && import.meta.env
      ? (import.meta.env.VITE_API_BASE_URL as string | undefined)
      : undefined) ?? ""
  )
    .trim()
    .replace(/\/+$/, "");
  const qrUrl = `${apiBase}/api/books/${encodeURIComponent(book.isbn13)}/qr.svg`;

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      return;
    }
    const timer = window.setTimeout(() => {
      setRecentQueries(recordRecentSearch(book.isbn13, trimmed));
    }, 900);
    return () => window.clearTimeout(timer);
  }, [book.isbn13, query]);

  async function handleClearCache() {
    await clearIndexCache();
    setCacheCleared(true);
  }

  useEffect(() => {
    onSearchStateChange?.(query, sortOrder, mode);
  }, [query, sortOrder, mode, onSearchStateChange]);

  async function handleCopyLink() {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(window.location.href);
        setCopiedLink(true);
        window.setTimeout(() => setCopiedLink(false), 1800);
      }
    } catch {
      // Ignore clipboard failures in restricted contexts.
    }
  }

  const result = useMemo(
    () =>
      searchBookIndex(index, query, {
        mode,
        sortOrder,
        chapters: book.chapters,
      }),
    [index, query, mode, sortOrder, book.chapters],
  );

  const hasChapters = book.chapters.length > 0;
  const versionMismatch = index.normalizer_version !== NORMALIZER_VERSION;
  const maxHitCount = useMemo(
    () => Math.max(1, ...result.hits.map((h) => h.count)),
    [result.hits],
  );
  const showTermBreakdown = result.normalizedTerms.length > 1;
  const densityKey = `${result.normalizedTerms.join("|")}-${mode}`;
  const suggestions = useMemo(() => {
    if (result.hits.length > 0 || result.normalizedTerms.length !== 1) {
      return [];
    }
    return suggestSimilarTerms(index, result.normalizedTerms[0], 3);
  }, [index, result.hits.length, result.normalizedTerms]);

  function handleSelectPage(pageIdx: number) {
    setHighlightedPageIdx(pageIdx);
    const el = rowRefs.current.get(pageIdx);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.05rem" }}>
      <section className="panel book-header">
        <div className="book-header-top">
          <div className="book-card-badges">
            <span className="badge badge-full">Full index</span>
            <span className="badge badge-license">{book.license}</span>
            <span className="badge badge-requested">
              <SealIcon />
              Counts &amp; pages only
            </span>
            {fromCache && <span className="badge badge-requested">Cached locally</span>}
          </div>
          <div className="no-print" style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => window.print()}
              title="Print a shelf QR sticker and top page-reference sheet"
            >
              Print QR card
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => void handleCopyLink()}
              title="Copy deep link to this book and active search"
            >
              {copiedLink ? "Copied!" : "Copy link"}
            </button>
          </div>
        </div>
        <h2>{book.title}</h2>
        <div className="book-meta-row">
          <span>{book.author}</span>
          {book.edition && <span>{book.edition}</span>}
          <span className="mono-meta">ISBN {book.isbn13}</span>
          <span className="mono-meta">{index.total_pages} pages</span>
        </div>

        {versionMismatch && (
          <div className="alert-banner alert-warn" role="status">
            <AlertCircleIcon />
            <span>
              <strong>Normalizer version mismatch:</strong> This index was built with{" "}
              <code>{index.normalizer_version}</code>, while the app uses{" "}
              <code>{NORMALIZER_VERSION}</code>. Some stemmed queries may differ.
            </span>
          </div>
        )}
      </section>

      <section className="panel" aria-label="Search book index">
        <label
          htmlFor="book-search-input"
          className="lookup-label"
          style={{ display: "block", marginBottom: "0.48rem" }}
        >
          Search inside this edition
        </label>
        <div className="input-frame search-frame">
          <span style={{ color: "var(--text-muted)", display: "inline-flex" }} aria-hidden="true">
            <SearchIcon />
          </span>
          <input
            id="book-search-input"
            type="search"
            autoFocus
            autoComplete="off"
            placeholder="Search a term (e.g., algorithm, graph -memory)..."
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setHighlightedPageIdx(null);
            }}
            onKeyDown={(e) => {
              if (e.key === "Escape" && query) {
                e.preventDefault();
                setQuery("");
                setHighlightedPageIdx(null);
              }
            }}
          />
        </div>

        {recentQueries.length > 0 && (
          <div className="recent-row">
            <span className="hint-muted">Recent:</span>
            {recentQueries.map((term) => (
              <button
                key={term}
                type="button"
                className="btn-chip"
                onClick={() => {
                  setQuery(term);
                  setHighlightedPageIdx(null);
                }}
              >
                {term}
              </button>
            ))}
            <button
              type="button"
              className="link-btn"
              onClick={() => {
                clearRecentSearches(book.isbn13);
                setRecentQueries([]);
              }}
            >
              Clear
            </button>
          </div>
        )}

        {(result.normalizedTerms.length > 0 ||
          result.excludedTerms.length > 0 ||
          result.droppedStopwords.length > 0) && (
          <div className="token-row" aria-live="polite">
            {result.normalizedTerms.length > 0 && (
              <>
                <span>Searched tokens:</span>
                {result.normalizedTerms.map((tok) => (
                  <span key={tok} className="token-pill">
                    {tok}
                  </span>
                ))}
              </>
            )}
            {result.excludedTerms.length > 0 && (
              <>
                <span>Excluding:</span>
                {result.excludedTerms.map((tok) => (
                  <span key={tok} className="token-pill dropped">
                    -{tok}
                  </span>
                ))}
              </>
            )}
            {result.droppedStopwords.length > 0 && (
              <>
                <span>Ignored:</span>
                {result.droppedStopwords.map((sw) => (
                  <span key={sw} className="token-pill dropped">
                    {sw}
                  </span>
                ))}
              </>
            )}
          </div>
        )}
      </section>

      {query.trim().length > 0 && (
        <>
          <div className="sr-only" aria-live="polite" aria-atomic="true">
            {result.normalizedTerms.length === 0
              ? "No searchable terms in query."
              : `${result.totalOccurrences} total hits across ${result.matchedPagesCount} pages.`}
          </div>
          <div className="kpi-grid" aria-live="polite">
            <div className="kpi-card">
              <div className="kpi-label">Total hits</div>
              <div className="kpi-value">{result.totalOccurrences}</div>
            </div>
            <div className="kpi-card kpi-secondary">
              <div className="kpi-label">Matched pages</div>
              <div className="kpi-value">{result.matchedPagesCount}</div>
              <div className="kpi-sub">of {index.total_pages} pages</div>
            </div>
            <div className="kpi-card kpi-amber">
              <div className="kpi-label">Peak page</div>
              <div className="kpi-value">
                {result.peakPage ? `p. ${result.peakPage.pageLabel}` : "—"}
              </div>
              {result.peakPage && (
                <div className="kpi-sub">&times;{result.peakPage.count} hits</div>
              )}
            </div>
          </div>

          <section className="panel">
            <DensityBar
              totalPages={index.total_pages}
              pageLabels={index.page_labels}
              hits={result.hits}
              highlightedPageIdx={highlightedPageIdx}
              onSelectPage={handleSelectPage}
              chapters={book.chapters}
              animationKey={densityKey}
            />
          </section>

          <section className="panel" style={{ display: "flex", flexDirection: "column", gap: "0.9rem" }}>
            <div className="controls-bar">
              <div className="control-group">
                <span className="control-label">Sort</span>
                <div className="segmented" role="group" aria-label="Sort results">
                  {(
                    [
                      ["frequency", "Frequency"],
                      ["page", "Page order"],
                      ["density", "Density"],
                    ] as const
                  ).map(([val, label]) => (
                    <button
                      key={val}
                      type="button"
                      aria-pressed={sortOrder === val}
                      onClick={() => setSortOrder(val)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              {result.normalizedTerms.length > 1 && (
                <div className="control-group">
                  <span className="control-label">Match</span>
                  <div className="segmented" role="group" aria-label="Multi-term match mode">
                    <button
                      type="button"
                      aria-pressed={mode === "all"}
                      onClick={() => setMode("all")}
                    >
                      All
                    </button>
                    <button
                      type="button"
                      aria-pressed={mode === "any"}
                      onClick={() => setMode("any")}
                    >
                      Any
                    </button>
                  </div>
                </div>
              )}

              {hasChapters && (
                <label className="toggle-label">
                  <input
                    type="checkbox"
                    checked={groupByChapter}
                    onChange={(e) => setGroupByChapter(e.target.checked)}
                  />
                  Group by chapter
                </label>
              )}

              {result.hits.length > 0 && (
                <div className="control-group">
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() =>
                      downloadTextFile(
                        `${book.isbn13}-hits.csv`,
                        hitsToCsv(result.hits),
                        "text/csv;charset=utf-8",
                      )
                    }
                  >
                    Export CSV
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() =>
                      downloadTextFile(
                        `${book.isbn13}-hits.json`,
                        hitsToJson(book.isbn13, query, result.hits),
                        "application/json;charset=utf-8",
                      )
                    }
                  >
                    Export JSON
                  </button>
                </div>
              )}
            </div>

            {result.normalizedTerms.length === 0 && (
              <div className="empty-state">
                <NoMatchesArt />
                <strong>No searchable terms in that query.</strong>
                <p>Common stopwords, single characters, and pure numbers are ignored.</p>
              </div>
            )}

            {result.normalizedTerms.length > 0 && result.hits.length === 0 && (
              <div className="empty-state">
                <NoMatchesArt />
                <strong>No matching pages found.</strong>
                <p>
                  {result.normalizedTerms.length > 1 && mode === "all"
                    ? "Try switching match mode to “Any” or using a single keyword."
                    : "Try a broader term or alternate spelling."}
                </p>
                {suggestions.length > 0 && (
                  <div className="token-row" style={{ justifyContent: "center" }}>
                    <span>Did you mean:</span>
                    {suggestions.map((suggestion) => (
                      <button
                        key={suggestion}
                        type="button"
                        className="btn-chip"
                        onClick={() => {
                          setQuery(suggestion);
                          setHighlightedPageIdx(null);
                        }}
                      >
                        {suggestion}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {result.hits.length > 0 && !groupByChapter && (
              <ul className="results-list">
                {result.hits.map((hit) => (
                  <HitRow
                    key={hit.pageIdx}
                    hit={hit}
                    maxCount={maxHitCount}
                    showTermBreakdown={showTermBreakdown}
                    highlighted={highlightedPageIdx === hit.pageIdx}
                    registerRef={(el) => {
                      if (el) {
                        rowRefs.current.set(hit.pageIdx, el);
                      } else {
                        rowRefs.current.delete(hit.pageIdx);
                      }
                    }}
                  />
                ))}
              </ul>
            )}

            {result.hits.length > 0 && groupByChapter && (
              <div style={{ display: "flex", flexDirection: "column", gap: "1.1rem" }}>
                {result.chapterGroups.map((group) => (
                  <div key={group.key} className="chapter-group">
                    <div className="chapter-heading">
                      <h4>{group.title}</h4>
                      <span className="chapter-range">
                        {group.startPage !== null && group.endPage !== null
                          ? `pp. ${group.startPage}–${group.endPage} · `
                          : ""}
                        &times;{group.totalCount}
                      </span>
                    </div>
                    <ul className="results-list">
                      {group.hits.map((hit) => (
                        <HitRow
                          key={hit.pageIdx}
                          hit={hit}
                          maxCount={maxHitCount}
                          showTermBreakdown={showTermBreakdown}
                          highlighted={highlightedPageIdx === hit.pageIdx}
                          registerRef={(el) => {
                            if (el) {
                              rowRefs.current.set(hit.pageIdx, el);
                            } else {
                              rowRefs.current.delete(hit.pageIdx);
                            }
                          }}
                        />
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}

      {query.trim().length === 0 && (
        <section className="panel empty-state">
          <NoMatchesArt />
          <strong>Ready to search {index.total_pages} pages.</strong>
          <p>
            Type one or more terms above to view printed page labels, occurrence counts, and a page-edge distribution spectrum.
          </p>
        </section>
      )}

      <details className="panel info-panel no-print">
        <summary className="info-summary">Index metadata &amp; cache</summary>
        <div className="info-grid">
          <div>
            <span className="kpi-label">Schema version</span>
            <div className="mono-meta">{index.schema_version}</div>
          </div>
          <div>
            <span className="kpi-label">Normalizer</span>
            <div className="mono-meta">{index.normalizer_version}</div>
          </div>
          <div>
            <span className="kpi-label">OCR version</span>
            <div className="mono-meta">{index.ocr_version}</div>
          </div>
          <div>
            <span className="kpi-label">Pages</span>
            <div className="mono-meta">{index.total_pages}</div>
          </div>
          <div>
            <span className="kpi-label">Source</span>
            <div className="mono-meta">{index.source_type}</div>
          </div>
          <div>
            <span className="kpi-label">Cache state</span>
            <div className="mono-meta">
              {cacheCleared ? "Cleared" : fromCache ? "Served from cache" : "Fresh fetch"}
            </div>
          </div>
        </div>
        <div style={{ marginTop: "0.85rem" }}>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => void handleClearCache()}
            disabled={cacheCleared}
          >
            {cacheCleared ? "Local index cache cleared" : "Clear local index cache"}
          </button>
        </div>
      </details>

      <section className="panel print-qr-card" aria-label="Printable shelf QR sticker">
        <div className="print-qr-inner">
          {qrError ? (
            <div className="print-qr-fallback mono-meta">
              QR unavailable offline · ISBN {book.isbn13}
            </div>
          ) : (
            <img
              src={qrUrl}
              alt={`QR code linking to ${book.title}`}
              className="print-qr-img"
              onError={() => setQrError(true)}
            />
          )}
          <div className="print-qr-meta">
            <h3 style={{ margin: 0, fontFamily: "var(--font-serif)" }}>{book.title}</h3>
            <p className="hint-muted" style={{ margin: "0.2rem 0" }}>
              {book.author} · ISBN <span className="mono-meta">{book.isbn13}</span>
            </p>
            <p className="mono-meta" style={{ margin: 0, fontSize: "0.75rem" }}>
              Non-consumptive index ({book.license}) · {index.total_pages} pages
            </p>
            {result.hits.length > 0 && (
              <p className="mono-meta" style={{ margin: "0.45rem 0 0", fontSize: "0.75rem" }}>
                Top refs for &ldquo;{query.trim()}&rdquo;:{" "}
                {result.hits
                  .slice(0, 6)
                  .map((h) => `p.${h.pageLabel}(×${h.count})`)
                  .join(", ")}
              </p>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
