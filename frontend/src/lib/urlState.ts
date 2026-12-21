import type { SearchMode, SortOrder } from "./search";
import { isValidIsbn13, normalizeIsbn13 } from "./isbn";

export interface UrlSearchState {
  isbn: string | null;
  q: string;
  sort: SortOrder;
  mode: SearchMode;
}

const VALID_SORTS: ReadonlySet<string> = new Set(["frequency", "page", "density"]);
const VALID_MODES: ReadonlySet<string> = new Set(["all", "any"]);

export function parseUrlState(search: string): UrlSearchState {
  const params = new URLSearchParams(search.startsWith("?") ? search.slice(1) : search);
  const rawIsbn = params.get("isbn");
  const normalizedIsbn = rawIsbn ? normalizeIsbn13(rawIsbn) : "";
  const isbn = normalizedIsbn && isValidIsbn13(normalizedIsbn) ? normalizedIsbn : null;

  const rawQ = params.get("q") ?? "";
  const q = rawQ.slice(0, 200);

  const rawSort = params.get("sort") ?? "frequency";
  const sort: SortOrder = VALID_SORTS.has(rawSort) ? (rawSort as SortOrder) : "frequency";

  const rawMode = params.get("mode") ?? "all";
  const mode: SearchMode = VALID_MODES.has(rawMode) ? (rawMode as SearchMode) : "all";

  return { isbn, q, sort, mode };
}

export function serializeUrlState(state: UrlSearchState): string {
  const params = new URLSearchParams();
  if (state.isbn && isValidIsbn13(state.isbn)) {
    params.set("isbn", normalizeIsbn13(state.isbn));
    if (state.q.trim()) {
      params.set("q", state.q);
    }
    if (state.sort !== "frequency") {
      params.set("sort", state.sort);
    }
    if (state.mode !== "all") {
      params.set("mode", state.mode);
    }
  }
  const encoded = params.toString();
  return encoded ? `?${encoded}` : "";
}
