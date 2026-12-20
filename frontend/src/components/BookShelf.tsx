import type { BookSummary } from "../types";
import {
  AlertCircleIcon,
  ArrowRightIcon,
  BookCoverGlyph,
  EmptyShelfArt,
  getJacketStyle,
} from "./Graphics";

interface BookShelfProps {
  books: BookSummary[];
  loading: boolean;
  error: string | null;
  onSelectBook: (isbn13: string) => void;
  onRetry: () => void;
}

function tierStamp(tier: string): { label: string; cue: string } {
  if (tier === "full_index") {
    return { label: "Full index", cue: "Open index" };
  }
  if (tier === "metadata_only") {
    return { label: "Metadata", cue: "View details" };
  }
  return { label: "Requested", cue: "View status" };
}

function ShelfSkeleton() {
  return (
    <div className="book-grid" role="status" aria-label="Loading catalog">
      {[0, 1, 2].map((i) => (
        <div key={i} className="skeleton-card" aria-hidden="true">
          <div className="skeleton-block skeleton-jacket" />
          <div className="skeleton-body">
            <div className="skeleton-block skeleton-line" style={{ width: "68%" }} />
            <div className="skeleton-block skeleton-line" style={{ width: "92%" }} />
            <div className="skeleton-block skeleton-line" style={{ width: "44%" }} />
          </div>
        </div>
      ))}
    </div>
  );
}

export function BookShelf({
  books,
  loading,
  error,
  onSelectBook,
  onRetry,
}: BookShelfProps) {
  return (
    <section className="panel" aria-labelledby="shelf-heading">
      <div className="section-header">
        <h3 id="shelf-heading">Catalog Shelf</h3>
        {!loading && !error && (
          <span className="shelf-count">
            {books.length} {books.length === 1 ? "edition" : "editions"}
          </span>
        )}
      </div>

      {loading && <ShelfSkeleton />}

      {!loading && error && (
        <div className="alert-banner alert-error" role="alert">
          <AlertCircleIcon />
          <div>
            <strong>Could not reach the catalog backend.</strong> {error}
            <div style={{ marginTop: "0.6rem" }}>
              <button type="button" className="btn btn-sm" onClick={onRetry}>
                Retry
              </button>
            </div>
          </div>
        </div>
      )}

      {!loading && !error && books.length === 0 && (
        <div className="empty-state">
          <EmptyShelfArt />
          <strong>No books in catalog yet.</strong>
          <p>
            Run <code>python -m backend.scripts.seed --demo</code> to load sample editions.
          </p>
        </div>
      )}

      {!loading && !error && books.length > 0 && (
        <div className="book-grid">
          {books.map((book, idx) => {
            const tier = tierStamp(book.coverage_tier);
            const jacket = getJacketStyle(book.isbn13);
            return (
              <button
                key={book.isbn13}
                type="button"
                className="book-card"
                style={{ animationDelay: `${Math.min(idx, 8) * 55}ms` }}
                onClick={() => onSelectBook(book.isbn13)}
              >
                <div
                  className="book-jacket"
                  style={{
                    background: `linear-gradient(145deg, ${jacket.bg} 0%, ${jacket.spine} 100%)`,
                  }}
                >
                  <div className="jacket-top">
                    <div className="jacket-badges">
                      <span className="jacket-stamp">{tier.label}</span>
                      <span className="jacket-stamp">{book.license}</span>
                    </div>
                    <BookCoverGlyph variant={jacket.glyphVariant} color={jacket.foil} />
                  </div>
                  <h4 className="book-jacket-title">{book.title}</h4>
                </div>
                <div className="book-card-body">
                  <p className="book-card-author">
                    {book.author}
                    {book.edition ? ` · ${book.edition}` : ""}
                  </p>
                  <div className="book-card-meta-row">
                    <span>ISBN {book.isbn13}</span>
                    <span>
                      {book.total_pages !== null ? `${book.total_pages} pp.` : "Pages n/a"}
                    </span>
                  </div>
                  <div className="book-card-footer">
                    <span>{tier.cue}</span>
                    <span className="open-cue-arrow">
                      <ArrowRightIcon />
                    </span>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
