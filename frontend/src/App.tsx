import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { BookSearchView } from "./components/BookSearchView";
import { BookShelf } from "./components/BookShelf";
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
import type { BookDetail, BookIndexPayload, BookSummary } from "./types";

const LazyBarcodeScanner = lazy(() => import("./components/BarcodeScanner"));

type Theme = "light" | "dark";

type ViewState =
  | { kind: "shelf" }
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

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("pageindex-theme", theme);
    } catch {
      // Ignore storage failures in private browsing.
    }
  }, [theme]);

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

  const openBook = useCallback(async (isbn13: string) => {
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
  }, []);

  const toggleTheme = () => setTheme((t) => (t === "light" ? "dark" : "light"));

  return (
    <div className="app-shell">
      <header className="site-header">
        <div className="header-inner">
          <button
            type="button"
            className="brand-button"
            onClick={() => setView({ kind: "shelf" })}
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
            {view.kind !== "shelf" && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setView({ kind: "shelf" })}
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

      <main className="main-content">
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
                  onOpenScanner={() => setScannerOpen(true)}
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
      </main>

      <footer className="site-footer">
        <span>PageIndex · Counts &amp; page labels only</span>
        <span className="mono-meta">
          Theme: {theme === "light" ? "Reading Room" : "Midnight Archive"}
        </span>
      </footer>

      {scannerOpen && (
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
              setScannerOpen(false);
              void openBook(isbn);
            }}
            onClose={() => setScannerOpen(false)}
          />
        </Suspense>
      )}
    </div>
  );
}
