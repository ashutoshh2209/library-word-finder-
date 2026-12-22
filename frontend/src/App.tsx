import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { BookCompareView } from "./components/BookCompareView";
import { BookSearchView } from "./components/BookSearchView";
import { BookShelf } from "./components/BookShelf";
import { ErrorBoundary } from "./components/ErrorBoundary";
import {
  MetadataOnlyView,
  NotIndexedView,
  RestrictedLicenseView,
} from "./components/FallbackStates";
import {
  AlertCircleIcon,
  ArrowLeftIcon,
  BrandMark,
  HeroIndexGraphic,
  MoonIcon,
  SealIcon,
  SunIcon,
} from "./components/Graphics";
import { IsbnLookup } from "./components/IsbnLookup";
import { fetchBookDetail, fetchBookIndex, fetchBooks } from "./lib/api";
import { parseUrlState, serializeUrlState } from "./lib/urlState";
import type { SearchMode, SortOrder } from "./lib/search";
import type { BookDetail, BookIndexPayload, BookSummary } from "./types";

const LazyBarcodeScanner = lazy(() => import("./components/BarcodeScanner"));

type Theme = "light" | "dark";

type ViewState =
  | { kind: "shelf" }
  | { kind: "compare" }
  | { kind: "loading_book"; isbn13: string }
  | { kind: "search"; book: BookDetail; index: BookIndexPayload; fromCache: boolean }
  | { kind: "metadata_only"; book: BookDetail }
  | { kind: "not_indexed"; isbn13: string; requestCount: number }
  | { kind: "restricted"; isbn13: string }
  | { kind: "error"; message: string };

function getInitialTheme(): Theme {
  if (typeof document !== "undefined") {
    const attr = document.documentElement.getAttribute("data-theme");
    if (attr === "dark" || attr === "light") {
      return attr;
    }
  }
  return "light";
}

export default function App() {
  const [theme, setTheme] = useState<Theme>(getInitialTheme);
  const [books, setBooks] = useState<BookSummary[]>([]);
  const [shelfLoading, setShelfLoading] = useState(true);
  const [shelfError, setShelfError] = useState<string | null>(null);
  const [view, setView] = useState<ViewState>({ kind: "shelf" });
  const [scannerOpen, setScannerOpen] = useState(false);
  const [isOffline, setIsOffline] = useState<boolean>(
    typeof navigator !== "undefined" ? !navigator.onLine : false,
  );
  const lastFocusedBeforeScannerRef = useRef<HTMLElement | null>(null);
  const [initialSearchParams, setInitialSearchParams] = useState<{
    q: string;
    sort: SortOrder;
    mode: SearchMode;
  }>({ q: "", sort: "frequency", mode: "all" });

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    const onOnline = () => setIsOffline(false);
    const onOffline = () => setIsOffline(true);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  const openScanner = useCallback(() => {
    lastFocusedBeforeScannerRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setScannerOpen(true);
  }, []);

  const closeScanner = useCallback(() => {
    setScannerOpen(false);
    window.setTimeout(() => {
      lastFocusedBeforeScannerRef.current?.focus();
    }, 0);
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("pageindex-theme", theme);
    } catch {
      // Ignore storage failures in private browsing.
    }
  }, [theme]);

  const replaceUrl = useCallback(
    (isbn: string | null, q = "", sort: SortOrder = "frequency", mode: SearchMode = "all") => {
      if (typeof window === "undefined") {
        return;
      }
      const nextSearch = serializeUrlState({ isbn, q, sort, mode });
      const nextUrl = `${window.location.pathname}${nextSearch}${window.location.hash}`;
      window.history.replaceState(null, "", nextUrl);
    },
    [],
  );

  const loadShelf = useCallback(async () => {
    setShelfLoading(true);
    setShelfError(null);
    try {
      const items = await fetchBooks();
      setBooks(items);
    } catch (err) {
      setShelfError(
        err instanceof Error
          ? err.message
          : "Ensure the FastAPI server is running on port 8000.",
      );
    } finally {
      setShelfLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadShelf();
  }, [loadShelf]);

  const openBook = useCallback(async (isbn13: string, preserveInitial = false) => {
    if (!preserveInitial) {
      setInitialSearchParams({ q: "", sort: "frequency", mode: "all" });
      replaceUrl(isbn13);
    }
    setView({ kind: "loading_book", isbn13 });
    try {
      const detailResult = await fetchBookDetail(isbn13);
      if (detailResult.status === "not_indexed") {
        setView({
          kind: "not_indexed",
          isbn13: detailResult.isbn13,
          requestCount: detailResult.requestCount,
        });
        return;
      }
      if (detailResult.status === "restricted") {
        setView({ kind: "restricted", isbn13: detailResult.isbn13 });
        return;
      }
      if (detailResult.status === "invalid_isbn") {
        setView({ kind: "error", message: detailResult.detail });
        return;
      }

      const book = detailResult.book;
      if (book.coverage_tier !== "full_index" || !book.index_url) {
        setView({ kind: "metadata_only", book });
        return;
      }

      const indexResult = await fetchBookIndex(book.isbn13);
      if (indexResult.status === "restricted") {
        setView({ kind: "restricted", isbn13: book.isbn13 });
        return;
      }
      if (indexResult.status === "not_found") {
        setView({ kind: "metadata_only", book });
        return;
      }
      if (indexResult.status === "invalid_isbn") {
        setView({ kind: "error", message: indexResult.detail });
        return;
      }

      setView({
        kind: "search",
        book,
        index: indexResult.index,
        fromCache: indexResult.fromCache,
      });
    } catch (err) {
      setView({
        kind: "error",
        message:
          err instanceof Error
            ? err.message
            : "Unexpected error while loading book.",
      });
    }
  }, [replaceUrl]);

  // Hydrate initial deep link (?isbn=...&q=...&sort=...&mode=...) once on mount.
  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    const parsed = parseUrlState(window.location.search);
    if (parsed.isbn) {
      setInitialSearchParams({ q: parsed.q, sort: parsed.sort, mode: parsed.mode });
      void openBook(parsed.isbn, true);
    }
  }, [openBook]);

  // Keyboard ergonomics: "/" focuses search/ISBN input, "Escape" closes scanner.
  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && scannerOpen) {
        event.preventDefault();
        closeScanner();
        return;
      }
      if (event.key === "/" && !event.ctrlKey && !event.metaKey && !event.altKey) {
        const target = event.target as HTMLElement | null;
        const tag = target?.tagName?.toLowerCase();
        if (tag === "input" || tag === "textarea" || tag === "select" || target?.isContentEditable) {
          return;
        }
        const searchEl = document.getElementById("book-search-input") as HTMLInputElement | null;
        const isbnEl = document.getElementById("isbn-input") as HTMLInputElement | null;
        const focusTarget = searchEl ?? isbnEl;
        if (focusTarget) {
          event.preventDefault();
          focusTarget.focus();
        }
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [scannerOpen, closeScanner]);

  const returnToShelf = useCallback(() => {
    setView({ kind: "shelf" });
    setInitialSearchParams({ q: "", sort: "frequency", mode: "all" });
    replaceUrl(null);
  }, [replaceUrl]);

  const toggleTheme = () => setTheme((t) => (t === "light" ? "dark" : "light"));

  return (
    <div className="app-shell">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>
      <header className="site-header">
        <div className="header-inner">
          <button
            type="button"
            className="brand-button"
            onClick={returnToShelf}
            aria-label="PageIndex home"
          >
            <BrandMark />
            <div className="brand-wordmark">
              <h1 className="brand-title">PageIndex</h1>
              <span className="brand-sub">Non-consumptive index</span>
            </div>
          </button>

          <div className="header-actions">
            <span className="nc-pill">
              <SealIcon />
              Counts &amp; pages only &mdash; no book text
            </span>
            {view.kind === "shelf" &&
              books.filter((b) => b.coverage_tier === "full_index").length >= 2 && (
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => setView({ kind: "compare" })}
                >
                  Compare books
                </button>
              )}
            {view.kind !== "shelf" && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={returnToShelf}
              >
                <ArrowLeftIcon />
                Back to shelf
              </button>
            )}
            <button
              type="button"
              className="icon-btn"
              onClick={toggleTheme}
              aria-label={
                theme === "light"
                  ? "Switch to Midnight Archive dark theme"
                  : "Switch to Reading Room light theme"
              }
              title={theme === "light" ? "Dark theme" : "Light theme"}
            >
              {theme === "light" ? <MoonIcon /> : <SunIcon />}
            </button>
          </div>
        </div>
      </header>

      <main id="main-content" className="main-content" tabIndex={-1}>
        {isOffline && (
          <div className="alert-banner alert-warn" role="status">
            <AlertCircleIcon />
            <span>
              <strong>You are offline.</strong> Already-cached books remain searchable locally.
            </span>
          </div>
        )}
        <ErrorBoundary onReset={returnToShelf}>
          {view.kind === "shelf" && (
            <>
              <section className="hero-split">
                <div className="hero-left">
                  <span className="hero-eyebrow">Physical Book Search Engine</span>
                  <h2 className="hero-heading">Ctrl+F for physical books.</h2>
                  <p className="hero-lead">
                    Scan an ISBN-13 barcode or pick a cataloged edition to search normalized word counts and exact printed page labels directly in your browser.
                  </p>
                  <IsbnLookup
                    onLookup={(isbn) => void openBook(isbn)}
                    onOpenScanner={openScanner}
                  />
                </div>
                <HeroIndexGraphic />
              </section>

              <BookShelf
                books={books}
                loading={shelfLoading}
                error={shelfError}
                onSelectBook={(isbn) => void openBook(isbn)}
                onRetry={() => void loadShelf()}
              />
            </>
          )}

          {view.kind === "compare" && <BookCompareView books={books} />}

          {view.kind === "loading_book" && (
            <section className="panel state-card" role="status">
              <strong>Loading index for <span className="tabular">{view.isbn13}</span>&hellip;</strong>
              <p>Fetching edition metadata and non-consumptive term frequencies.</p>
            </section>
          )}

          {view.kind === "search" && (
            <BookSearchView
              book={view.book}
              index={view.index}
              fromCache={view.fromCache}
              initialQuery={initialSearchParams.q}
              initialSort={initialSearchParams.sort}
              initialMode={initialSearchParams.mode}
              onSearchStateChange={(q, sort, mode) => replaceUrl(view.book.isbn13, q, sort, mode)}
            />
          )}

          {view.kind === "metadata_only" && <MetadataOnlyView book={view.book} />}

          {view.kind === "not_indexed" && (
            <NotIndexedView
              isbn13={view.isbn13}
              initialRequestCount={view.requestCount}
            />
          )}

          {view.kind === "restricted" && (
            <RestrictedLicenseView isbn13={view.isbn13} />
          )}

          {view.kind === "error" && (
            <section className="panel">
              <div className="alert-banner alert-error" role="alert">
                <AlertCircleIcon />
                <div>
                  <strong>Could not open book.</strong> {view.message}
                </div>
              </div>
            </section>
          )}
        </ErrorBoundary>
      </main>

      <footer className="site-footer">
        <span>PageIndex · Counts &amp; page labels only</span>
        <span className="mono-meta">
          Theme: {theme === "light" ? "Reading Room" : "Midnight Archive"}
        </span>
      </footer>

      {scannerOpen && (
        <ErrorBoundary title="Barcode scanner error." onReset={closeScanner}>
          <Suspense
            fallback={
              <div className="modal-backdrop" role="status">
                <div className="modal-card empty-state">
                  <strong>Loading scanner&hellip;</strong>
                </div>
              </div>
            }
          >
            <LazyBarcodeScanner
              onDetected={(isbn) => {
                closeScanner();
                void openBook(isbn);
              }}
              onClose={closeScanner}
            />
          </Suspense>
        </ErrorBoundary>
      )}
    </div>
  );
}
