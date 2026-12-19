import type { BookIndexPayload } from "../types";

export interface CachedIndexEntry {
  isbn13: string;
  payload: BookIndexPayload;
  etag: string | null;
  normalizerVersion: string | null;
  cachedAt: number;
}

const DB_NAME = "pageindex-cache";
const DB_VERSION = 1;
const STORE_NAME = "indexes";

const memoryFallback = new Map<string, CachedIndexEntry>();

function hasIndexedDb(): boolean {
  try {
    return typeof indexedDB !== "undefined" && indexedDB !== null;
  } catch {
    return false;
  }
}

function openCacheDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "isbn13" });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error ?? new Error("Failed to open IndexedDB cache"));
  });
}

export async function getCachedIndex(isbn13: string): Promise<CachedIndexEntry | null> {
  if (!hasIndexedDb()) {
    return memoryFallback.get(isbn13) ?? null;
  }
  try {
    const db = await openCacheDb();
    return await new Promise<CachedIndexEntry | null>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readonly");
      const store = tx.objectStore(STORE_NAME);
      const req = store.get(isbn13);
      req.onsuccess = () => resolve((req.result as CachedIndexEntry | undefined) ?? null);
      req.onerror = () => reject(req.error ?? new Error("IndexedDB read failed"));
      tx.oncomplete = () => db.close();
    });
  } catch {
    return memoryFallback.get(isbn13) ?? null;
  }
}

export async function setCachedIndex(entry: CachedIndexEntry): Promise<void> {
  memoryFallback.set(entry.isbn13, entry);
  if (!hasIndexedDb()) {
    return;
  }
  try {
    const db = await openCacheDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      const store = tx.objectStore(STORE_NAME);
      const req = store.put(entry);
      req.onsuccess = () => resolve();
      req.onerror = () => reject(req.error ?? new Error("IndexedDB write failed"));
      tx.oncomplete = () => db.close();
    });
  } catch {
    // Keep memory fallback entry even if IndexedDB is blocked in private mode.
  }
}

export async function deleteCachedIndex(isbn13: string): Promise<void> {
  memoryFallback.delete(isbn13);
  if (!hasIndexedDb()) {
    return;
  }
  try {
    const db = await openCacheDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      const store = tx.objectStore(STORE_NAME);
      const req = store.delete(isbn13);
      req.onsuccess = () => resolve();
      req.onerror = () => reject(req.error ?? new Error("IndexedDB delete failed"));
      tx.oncomplete = () => db.close();
    });
  } catch {
    // Ignore storage errors on cleanup.
  }
}

export async function clearIndexCache(): Promise<void> {
  memoryFallback.clear();
  if (!hasIndexedDb()) {
    return;
  }
  try {
    const db = await openCacheDb();
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, "readwrite");
      const store = tx.objectStore(STORE_NAME);
      const req = store.clear();
      req.onsuccess = () => resolve();
      req.onerror = () => reject(req.error ?? new Error("IndexedDB clear failed"));
      tx.oncomplete = () => db.close();
    });
  } catch {
    // Ignore storage errors on cleanup.
  }
}
