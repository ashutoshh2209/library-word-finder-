import type { BookSummary } from "../types";

interface BookShelfProps {
  books: BookSummary[];
  loading: boolean;
  error: string | null;
  onSelectBook: (isbn13: string) => void;
  onRetry: () => void;
}

function tierLabel(tier: string): { label: string; className: string } {
  if (tier === "full_index") {
    return { label: "Full index", className: "badge badge-full" };
  }
  if (tier === "metadata_only") {
    return { label: "Metadata only", className: "badge badge-meta" };
  }
  return { label: "Requested", className: "badge badge-requested" };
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
          <span className="hint-muted">{books.length} {books.length === 1 ? "book" : "books"}</span>
        )}
      </div>

      {loading && (
        <div className="empty-state" role="status">
          <strong>Loading catalog…</strong>
          <p>Fetching book metadata from the API.</p>
        </div>
      )}

      {!loading && error && (
        <div className="alert-banner alert-error" role="alert">
          <strong>Could not reach the catalog backend.</strong> {error}
          <div style={{ marginTop: "0.6rem" }}>
            <button type="button" className="btn btn-sm" onClick={onRetry}>
              Retry
            </button>
          </div>
        </div>
      )}

      {!loading && !error && books.length === 0 && (
        <div className="empty-state">
          <strong>No books in catalog yet.</strong>
          <p>Run <code>python -m backend.scripts.seed --demo</code> to load sample books.</p>
        </div>
      )}

      {!loading && !error && books.length > 0 && (
        <div className="book-grid">
          {books.map((book) => {
            const tier = tierLabel(book.coverage_tier);
            return (
              <button
                key={book.isbn13}
                type="button"
                className="book-card"
                onClick={() => onSelectBook(book.isbn13)}
              >
                <div className="book-card-badges">
                  <span className={tier.className}>{tier.label}</span>
                  <span className="badge badge-license">{book.license}</span>
                </div>
                <h4 className="book-card-title">{book.title}</h4>
                <p className="book-card-author">
                  {book.author}
                  {book.edition ? ` · ${book.edition}` : ""}
                </p>
                <div className="book-card-footer">
                  <span>{book.isbn13}</span>
                  <span>
                    {book.total_pages !== null ? `${book.total_pages} pp.` : "Pages n/a"}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
