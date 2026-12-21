const STORAGE_PREFIX = "pageindex-recent:";
export const MAX_RECENT_SEARCHES = 6;

const memoryFallback = new Map<string, string[]>();

function storageKey(isbn13: string): string {
  return `${STORAGE_PREFIX}${isbn13}`;
}

function readRaw(key: string): string[] {
  try {
    if (typeof localStorage === "undefined") {
      return memoryFallback.get(key) ?? [];
    }
    const raw = localStorage.getItem(key);
    if (!raw) {
      return [];
    }
    const parsed = JSON.parse(raw) as unknown;
    return Array.isArray(parsed)
      ? parsed.filter((item): item is string => typeof item === "string")
      : [];
  } catch {
    return memoryFallback.get(key) ?? [];
  }
}

function writeRaw(key: string, items: string[]): void {
  memoryFallback.set(key, items);
  try {
    if (typeof localStorage !== "undefined") {
      localStorage.setItem(key, JSON.stringify(items));
    }
  } catch {
    // Ignore quota or private-mode errors.
  }
}

export function getRecentSearches(isbn13: string): string[] {
  return readRaw(storageKey(isbn13)).slice(0, MAX_RECENT_SEARCHES);
}

export function recordRecentSearch(isbn13: string, query: string): string[] {
  const trimmed = query.trim();
  if (!trimmed) {
    return getRecentSearches(isbn13);
  }
  const key = storageKey(isbn13);
  const lower = trimmed.toLowerCase();
  const next = [
    trimmed,
    ...readRaw(key).filter((item) => item.toLowerCase() !== lower),
  ].slice(0, MAX_RECENT_SEARCHES);
  writeRaw(key, next);
  return next;
}

export function clearRecentSearches(isbn13: string): void {
  const key = storageKey(isbn13);
  memoryFallback.delete(key);
  try {
    if (typeof localStorage !== "undefined") {
      localStorage.removeItem(key);
    }
  } catch {
    // Ignore storage errors.
  }
}
