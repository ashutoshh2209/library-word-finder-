import { useState, type FormEvent } from "react";
import { isValidIsbn13, normalizeIsbn13 } from "../lib/isbn";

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

  return (
    <section className="panel" aria-labelledby="isbn-lookup-heading">
      <form className="lookup-form" onSubmit={handleSubmit} noValidate>
        <label id="isbn-lookup-heading" htmlFor="isbn-input" className="lookup-label">
          Look up any book by ISBN-13
        </label>
        <div className="lookup-row">
          <input
            id="isbn-input"
            type="text"
            inputMode="numeric"
            autoComplete="off"
            spellCheck={false}
            className="text-input mono"
            placeholder="978-0-306-40615-7"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            aria-describedby="isbn-status"
          />
          <button type="submit" className="btn btn-primary" disabled={!valid || busy}>
            Look up
          </button>
          <button
            type="button"
            className="btn"
            onClick={onOpenScanner}
            disabled={busy}
          >
            Scan Barcode / QR
          </button>
        </div>
        <div className="lookup-meta">
          <span id="isbn-status" className={hasInput ? (valid ? "hint-ok" : "hint-err") : "hint-muted"}>
            {!hasInput && "Enter a 13-digit ISBN (hyphens optional)."}
            {hasInput && valid && `Valid ISBN-13: ${cleaned}`}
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
            Try unindexed sample: {SAMPLE_UNINDEXED_ISBN}
          </button>
        </div>
      </form>
    </section>
  );
}
