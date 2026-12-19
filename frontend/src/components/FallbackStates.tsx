import { useState } from "react";
import { requestBookIndex } from "../lib/api";
import type { BookDetail } from "../types";

export function MetadataOnlyView({ book }: { book: BookDetail }) {
  return (
    <section className="panel" style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
      <div className="book-card-badges">
        <span className="badge badge-meta">Metadata only</span>
        <span className="badge badge-license">{book.license}</span>
      </div>
      <h2 style={{ margin: 0, fontFamily: "var(--font-serif)" }}>{book.title}</h2>
      <div className="book-meta-row">
        <span>{book.author}</span>
        {book.edition && <span>{book.edition}</span>}
        <span style={{ fontFamily: "var(--font-mono)" }}>ISBN {book.isbn13}</span>
        {book.total_pages !== null && <span>{book.total_pages} pages</span>}
      </div>
      <div className="alert-banner alert-warn">
        Full word-level indexing is not yet available for this title. Bibliographic details and chapter ranges are shown below.
      </div>
      {book.chapters.length > 0 && (
        <div>
          <h3 style={{ margin: "0 0 0.25rem", fontFamily: "var(--font-serif)", fontSize: "1.05rem" }}>
            Table of Contents
          </h3>
          <ul className="toc-list">
            {book.chapters.map((ch) => (
              <li key={`${ch.order_idx}-${ch.title}`} className="toc-item">
                <span>{ch.title}</span>
                <span className="toc-pages">pp. {ch.start_page}–{ch.end_page}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

export function NotIndexedView({
  isbn13,
  initialRequestCount,
}: {
  isbn13: string;
  initialRequestCount: number;
}) {
  const [requestCount, setRequestCount] = useState(initialRequestCount);
  const [submitting, setSubmitting] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [cooldown, setCooldown] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleRequest() {
    setSubmitting(true);
    setError(null);
    setCooldown(null);
    try {
      const result = await requestBookIndex(isbn13);
      if (result.status === "recorded") {
        setRequestCount(result.requestCount);
        setConfirmed(true);
      } else if (result.status === "rate_limited") {
        setCooldown(result.retryAfterSeconds);
      } else {
        setError(result.detail);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not record your request.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="panel" style={{ display: "flex", flexDirection: "column", gap: "0.8rem" }}>
      <div className="book-card-badges">
        <span className="badge badge-requested">Not indexed yet</span>
      </div>
      <h2 style={{ margin: 0, fontFamily: "var(--font-serif)" }}>
        ISBN <span style={{ fontFamily: "var(--font-mono)" }}>{isbn13}</span> is not in the catalog
      </h2>
      <p style={{ margin: 0, color: "var(--text-muted)" }}>
        No non-consumptive word index exists for this edition yet. Add your vote so future indexing prioritizes popular titles.
      </p>
      <div className="lookup-meta">
        <span>
          Current requests: <strong style={{ fontFamily: "var(--font-mono)" }}>{requestCount}</strong>
        </span>
        <button
          type="button"
          className="btn btn-primary"
          onClick={handleRequest}
          disabled={submitting}
        >
          {submitting ? "Recording…" : "Request this book"}
        </button>
      </div>

      {confirmed && (
        <div className="alert-banner alert-ok" role="status">
          Request recorded! Total requests for <code>{isbn13}</code>: <strong>{requestCount}</strong>.
        </div>
      )}
      {cooldown !== null && (
        <div className="alert-banner alert-warn" role="alert">
          Rate limit reached. Please wait <strong>{cooldown}s</strong> before submitting another request.
        </div>
      )}
      {error && (
        <div className="alert-banner alert-error" role="alert">
          {error}
        </div>
      )}
    </section>
  );
}

export function RestrictedLicenseView({ isbn13 }: { isbn13: string }) {
  return (
    <section className="panel" style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
      <div className="book-card-badges">
        <span className="badge badge-restricted">License restricted</span>
      </div>
      <h2 style={{ margin: 0, fontFamily: "var(--font-serif)" }}>
        Unavailable in Commercial Mode
      </h2>
      <p style={{ margin: 0, color: "var(--text-muted)" }}>
        Book <code style={{ fontFamily: "var(--font-mono)" }}>{isbn13}</code> is currently restricted because its license does not permit commercial access while <code>COMMERCIAL_MODE</code> is enabled on the backend.
      </p>
    </section>
  );
}
