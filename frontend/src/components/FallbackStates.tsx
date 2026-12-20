import { useState } from "react";
import { requestBookIndex } from "../lib/api";
import type { BookDetail } from "../types";
import {
  AlertCircleIcon,
  CheckCircleIcon,
  EmptyShelfArt,
  MetadataCardArt,
  RestrictedSealArt,
} from "./Graphics";

export function MetadataOnlyView({ book }: { book: BookDetail }) {
  return (
    <section className="panel state-card">
      <MetadataCardArt />
      <div className="book-card-badges" style={{ justifyContent: "center" }}>
        <span className="badge badge-meta">Metadata only</span>
        <span className="badge badge-license">{book.license}</span>
      </div>
      <h2>{book.title}</h2>
      <div className="book-meta-row" style={{ justifyContent: "center" }}>
        <span>{book.author}</span>
        {book.edition && <span>{book.edition}</span>}
        <span className="mono-meta">ISBN {book.isbn13}</span>
        {book.total_pages !== null && (
          <span className="mono-meta">{book.total_pages} pages</span>
        )}
      </div>
      <div className="alert-banner alert-warn" style={{ width: "100%", textAlign: "left" }}>
        <AlertCircleIcon />
        <span>
          Full word-level indexing is not yet available for this edition. Bibliographic details and chapter ranges are shown below.
        </span>
      </div>
      {book.chapters.length > 0 && (
        <div style={{ width: "100%", textAlign: "left" }}>
          <h3 style={{ margin: "0.2rem 0 0", fontFamily: "var(--font-serif)", fontSize: "1.1rem" }}>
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
    <section className="panel state-card">
      <EmptyShelfArt />
      <div className="book-card-badges" style={{ justifyContent: "center" }}>
        <span className="badge badge-requested">Not indexed yet</span>
      </div>
      <h2>
        ISBN <span className="mono-meta" style={{ fontSize: "0.9em" }}>{isbn13}</span> is not on the shelf
      </h2>
      <p>
        No non-consumptive word index exists for this edition yet. Add your vote so future indexing prioritizes popular titles.
      </p>
      <div className="lookup-meta" style={{ justifyContent: "center", gap: "1rem", width: "100%" }}>
        <span>
          Current requests:{" "}
          <strong className="mono-meta" style={{ color: "var(--text)" }}>
            {requestCount}
          </strong>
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
        <div className="alert-banner alert-ok" role="status" style={{ width: "100%", textAlign: "left" }}>
          <CheckCircleIcon />
          <span>
            Request recorded! Total requests for <code>{isbn13}</code>:{" "}
            <strong className="tabular">{requestCount}</strong>.
          </span>
        </div>
      )}
      {cooldown !== null && (
        <div className="alert-banner alert-warn" role="alert" style={{ width: "100%", textAlign: "left" }}>
          <AlertCircleIcon />
          <span>
            Rate limit reached. Please wait <strong className="tabular">{cooldown}s</strong> before submitting another request.
          </span>
        </div>
      )}
      {error && (
        <div className="alert-banner alert-error" role="alert" style={{ width: "100%", textAlign: "left" }}>
          <AlertCircleIcon />
          <span>{error}</span>
        </div>
      )}
    </section>
  );
}

export function RestrictedLicenseView({ isbn13 }: { isbn13: string }) {
  return (
    <section className="panel state-card">
      <RestrictedSealArt />
      <div className="book-card-badges" style={{ justifyContent: "center" }}>
        <span className="badge badge-restricted">License restricted</span>
      </div>
      <h2>Unavailable in Commercial Mode</h2>
      <p>
        Edition <code className="mono-meta">{isbn13}</code> is currently restricted because its license does not permit commercial access while <code>COMMERCIAL_MODE</code> is enabled on the backend.
      </p>
    </section>
  );
}
