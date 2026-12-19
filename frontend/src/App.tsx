import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { BookSearchView } from "./components/BookSearchView";
import { BookShelf } from "./components/BookShelf";
import {
  MetadataOnlyView,
  NotIndexedView,
  RestrictedLicenseView,
} from "./components/FallbackStates";
import { IsbnLookup } from "./components/IsbnLookup";
import { fetchBookDetail, fetchBookIndex, fetchBooks } from "./lib/api";
import type { BookDetail, BookIndexPayload, BookSummary } from "./types";

const LazyBarcodeScanner = lazy(() => import("./components/BarcodeScanner"));

type ViewState =
  | { kind: "shelf" }
  | { kind: "loading_book"; isbn13: string }
  | { kind: "search"; book: BookDetail; index: BookIndexPayload; fromCache: boolean }
  | { kind: "metadata_only"; book: BookDetail }
  | { kind: "not_indexed"; isbn13: string; requestCount: number }
  | { kind: "restricted"; isbn13: string }
  | { kind: "error"; message: string };

export default function App() {
  const [books, setBooks] = useState<BookSummary[]>([]);
  const [shelfLoading, setShelfLoading] = useState(true);
  const [shelfError, setShelfError] = useState<string | null>(null);
  const [view, setView] = useState<ViewState>({ kind: "shelf" });
  const [scannerOpen, setScannerOpen] = useState(false);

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

  return (
    <div className="app-shell">
      <header className="site-header">
        <div className="header-inner">
          <div className="brand-group">
            <img src="/icon.svg" alt="" className="brand-mark" />
            <h1 className="brand-title">PageIndex</h1>
          </div>
          <div className="header-actions">
            <span className="nc-pill">Counts &amp; pages only &mdash; no book text</span>
            {view.kind !== "shelf" && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setView({ kind: "shelf" })}
              >
                &larr; Back to shelf
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="main-content">
        {view.kind === "shelf" && (
          <>
            <section className="intro-band">
              <h2>Ctrl+F for physical books</h2>
              <p>
                Pick a cataloged book or scan an ISBN-13 barcode to search normalized word counts and exact printed page labels right in your browser.
              </p>
            </section>
            <IsbnLookup
              onLookup={(isbn) => void openBook(isbn)}
              onOpenScanner={() => setScannerOpen(true)}
            />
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
          <section className="panel empty-state" role="status">
            <strong>Loading index for {view.isbn13}&hellip;</strong>
            <p>Fetching metadata and non-consumptive term frequencies.</p>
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
              <strong>Could not open book.</strong> {view.message}
            </div>
          </section>
        )}
      </main>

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
