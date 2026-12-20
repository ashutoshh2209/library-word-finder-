import { useState, type FormEvent } from "react";
import { isValidIsbn13, normalizeIsbn13 } from "../lib/isbn";
import { AlertCircleIcon, CheckCircleIcon, ViewfinderIcon } from "./Graphics";

const SAMPLE_UNINDEXED_ISBN = "9780201633610";

interface IsbnLookupProps {
  onLookup: (isbn13: string) => void;
  onOpenScanner: () => void;
  busy?: boolean;
}

export function IsbnLookup({ onLookup, onOpenScanner, busy = false }: IsbnLookupProps) {
  const [value, setValue] = useState("");
  const cleaned = normalizeIsbn13(value);
  const hasInput = cleaned.length > 0;
  const valid = isValidIsbn13(cleaned);

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!valid || busy) {
      return;
    }
    onLookup(cleaned);
  }

  const frameClass = `input-frame mono${
    hasInput ? (valid ? " is-valid" : " is-invalid") : ""
  }`;

  return (
    <section className="lookup-panel" aria-labelledby="isbn-lookup-heading">
      <form className="lookup-form" onSubmit={handleSubmit} noValidate>
        <label id="isbn-lookup-heading" htmlFor="isbn-input" className="lookup-label">
          Catalog Card · ISBN-13 Lookup
        </label>
        <div className="lookup-row">
          <div className={frameClass}>
            <input
              id="isbn-input"
              type="text"
              inputMode="numeric"
              autoComplete="off"
              spellCheck={false}
              placeholder="978-0-306-40615-7"
              value={value}
              onChange={(e) => setValue(e.target.value)}
              aria-describedby="isbn-status"
            />
            {hasInput && (
              <span
                className={valid ? "hint-ok" : "hint-err"}
                aria-hidden="true"
                style={{ display: "inline-flex" }}
              >
                {valid ? <CheckCircleIcon /> : <AlertCircleIcon />}
              </span>
            )}
          </div>
          <button type="submit" className="btn btn-primary" disabled={!valid || busy}>
            Look up
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onOpenScanner}
            disabled={busy}
          >
            <ViewfinderIcon />
            Scan Barcode / QR
          </button>
        </div>
        <div className="lookup-meta">
          <span
            id="isbn-status"
            className={`status-inline ${hasInput ? (valid ? "hint-ok" : "hint-err") : "hint-muted"}`}
          >
            {!hasInput && "Enter a 13-digit ISBN (hyphens optional)."}
            {hasInput && valid && `Valid checksum · ${cleaned}`}
            {hasInput && !valid && "Check digit or length does not match ISBN-13."}
          </span>
          <button
            type="button"
            className="btn-chip"
            onClick={() => {
              setValue(SAMPLE_UNINDEXED_ISBN);
              onLookup(SAMPLE_UNINDEXED_ISBN);
            }}
            title="Test the unindexed book request flow"
          >
            Try unindexed: {SAMPLE_UNINDEXED_ISBN}
          </button>
        </div>
      </form>
    </section>
  );
}
