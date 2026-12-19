const DIGITS_ONLY_RE = /^\d{13}$/;
const HYPHENATED_ISBN_RE = /(?:\d[\s-]?){12}\d/g;
const ISBN_PARAM_RE = /(?:isbn(?:-?13)?[:=]\s*)((?:\d[\s-]?){12}\d)/i;
const BOOKS_PATH_RE = /\/books\/((?:\d[\s-]?){12}\d)/i;

/** Strip hyphens, spaces, and surrounding whitespace from an ISBN string. */
export function normalizeIsbn13(raw: string): string {
  return raw.replace(/[-\s]+/g, "").trim();
}

/** Validate a 13-digit ISBN-13 using the standard weighted check digit. */
export function isValidIsbn13(raw: string): boolean {
  const cleaned = normalizeIsbn13(raw);
  if (!DIGITS_ONLY_RE.test(cleaned)) {
    return false;
  }
  let sum = 0;
  for (let i = 0; i < 12; i += 1) {
    const digit = cleaned.charCodeAt(i) - 48;
    sum += digit * (i % 2 === 0 ? 1 : 3);
  }
  const expected = (10 - (sum % 10)) % 10;
  const actual = cleaned.charCodeAt(12) - 48;
  return actual === expected;
}

/**
 * Extract a valid 13-digit ISBN from a scanned EAN-13 barcode or QR payload.
 * Handles plain strings (e.g. "978-0-306-40615-7"), query params ("?isbn=978..."),
 * path segments ("/books/978..."), and free text containing a valid ISBN-13.
 */
export function extractIsbnFromScan(raw: string): string | null {
  const trimmed = raw.trim();
  if (!trimmed) {
    return null;
  }

  // 1. Direct ISBN string
  const direct = normalizeIsbn13(trimmed);
  if (isValidIsbn13(direct)) {
    return direct;
  }

  // 2. Explicit query/URI pattern like ?isbn=978... or isbn:978...
  try {
    const parsedUrl = new URL(trimmed);
    for (const key of ["isbn", "isbn13", "ISBN", "ISBN13"]) {
      const val = parsedUrl.searchParams.get(key);
      if (val && isValidIsbn13(val)) {
        return normalizeIsbn13(val);
      }
    }
  } catch {
    // Not a full URL; fall through to regex extraction.
  }

  for (const pattern of [ISBN_PARAM_RE, BOOKS_PATH_RE]) {
    const match = trimmed.match(pattern);
    if (match?.[1] && isValidIsbn13(match[1])) {
      return normalizeIsbn13(match[1]);
    }
  }

  // 3. Fallback: scan for any valid 13-digit candidate (prefer 978/979 prefixes first).
  const matches = trimmed.match(HYPHENATED_ISBN_RE) ?? [];
  const candidates = matches.map(normalizeIsbn13).filter(isValidIsbn13);
  if (candidates.length === 0) {
    return null;
  }
  const bookland = candidates.find((c) => c.startsWith("978") || c.startsWith("979"));
  return bookland ?? candidates[0];
}
