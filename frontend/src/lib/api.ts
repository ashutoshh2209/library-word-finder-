import type {
  ApiErrorBody,
  BookDetail,
  BookIndexPayload,
  BookLookupResult,
  BookSummary,
  CoverageTier,
  IndexFetchResult,
  IndexRequestResponse,
  RequestBookResult,
} from "../types";
import { getCachedIndex, setCachedIndex } from "./cache";
import { normalizeIsbn13 } from "./isbn";

const rawBaseUrl =
  typeof import.meta !== "undefined" && import.meta.env
    ? (import.meta.env.VITE_API_BASE_URL as string | undefined)
    : undefined;

const API_BASE_URL = (rawBaseUrl ?? "").trim().replace(/\/+$/, "");

function apiUrl(path: string): string {
  return `${API_BASE_URL}${path}`;
}

async function readJsonSafe<T>(response: Response): Promise<T | null> {
  try {
    return (await response.json()) as T;
  } catch {
    return null;
  }
}

export async function fetchBooks(coverageTier?: CoverageTier): Promise<BookSummary[]> {
  const query = coverageTier ? `?coverage_tier=${encodeURIComponent(coverageTier)}` : "";
  const response = await fetch(apiUrl(`/api/books${query}`), {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`Failed to load books (HTTP ${response.status}).`);
  }
  return (await response.json()) as BookSummary[];
}

export async function fetchBookDetail(isbn13: string): Promise<BookLookupResult> {
  const cleaned = normalizeIsbn13(isbn13);
  const response = await fetch(apiUrl(`/api/books/${encodeURIComponent(cleaned)}`), {
    headers: { Accept: "application/json" },
  });

  if (response.ok) {
    const book = (await response.json()) as BookDetail;
    return { status: "ok", book };
  }

  const body = await readJsonSafe<ApiErrorBody>(response);
  if (response.status === 404) {
    return {
      status: "not_indexed",
      isbn13: body?.isbn13 ?? cleaned,
      requestCount: typeof body?.request_count === "number" ? body.request_count : 0,
    };
  }
  if (response.status === 403) {
    return {
      status: "restricted",
      isbn13: body?.isbn13 ?? cleaned,
    };
  }
  if (response.status === 400) {
    return {
      status: "invalid_isbn",
      isbn13: cleaned,
      detail: body?.detail ?? "Invalid ISBN-13 check digit.",
    };
  }

  throw new Error(`Failed to fetch book details (HTTP ${response.status}).`);
}

export async function fetchBookIndex(
  isbn13: string,
  options: { useCache?: boolean } = {},
): Promise<IndexFetchResult> {
  const { useCache = true } = options;
  const cleaned = normalizeIsbn13(isbn13);
  const cached = useCache ? await getCachedIndex(cleaned) : null;

  const headers: Record<string, string> = { Accept: "application/json" };
  if (cached?.etag) {
    headers["If-None-Match"] = cached.etag;
  }

  const response = await fetch(apiUrl(`/api/books/${encodeURIComponent(cleaned)}/index`), {
    headers,
  });

  if (response.status === 304 && cached) {
    return {
      status: "ok",
      index: cached.payload,
      etag: response.headers.get("etag") ?? cached.etag,
      schemaVersion:
        response.headers.get("x-index-schema-version") ?? cached.payload.schema_version,
      normalizerVersion:
        response.headers.get("x-normalizer-version") ?? cached.normalizerVersion,
      fromCache: true,
    };
  }

  if (response.ok) {
    const payload = (await response.json()) as BookIndexPayload;
    const etag = response.headers.get("etag");
    const schemaVersion =
      response.headers.get("x-index-schema-version") ?? payload.schema_version;
    const normalizerVersion =
      response.headers.get("x-normalizer-version") ?? payload.normalizer_version;

    if (useCache) {
      await setCachedIndex({
        isbn13: cleaned,
        payload,
        etag,
        normalizerVersion,
        cachedAt: Date.now(),
      });
    }

    return {
      status: "ok",
      index: payload,
      etag,
      schemaVersion,
      normalizerVersion,
      fromCache: false,
    };
  }

  const body = await readJsonSafe<ApiErrorBody>(response);
  if (response.status === 403) {
    return { status: "restricted", isbn13: body?.isbn13 ?? cleaned };
  }
  if (response.status === 404) {
    return { status: "not_found", isbn13: body?.isbn13 ?? cleaned };
  }
  if (response.status === 400) {
    return {
      status: "invalid_isbn",
      isbn13: cleaned,
      detail: body?.detail ?? "Invalid ISBN-13.",
    };
  }

  throw new Error(`Failed to load index (HTTP ${response.status}).`);
}

export async function requestBookIndex(isbn13: string): Promise<RequestBookResult> {
  const cleaned = normalizeIsbn13(isbn13);
  const response = await fetch(apiUrl(`/api/books/${encodeURIComponent(cleaned)}/request`), {
    method: "POST",
    headers: { Accept: "application/json" },
  });

  if (response.ok) {
    const body = (await response.json()) as IndexRequestResponse;
    return {
      status: "recorded",
      isbn13: body.isbn13,
      requestCount: body.request_count,
    };
  }

  const body = await readJsonSafe<ApiErrorBody>(response);
  if (response.status === 429) {
    const retryHeader = response.headers.get("retry-after");
    const parsedHeader = retryHeader ? Number.parseInt(retryHeader, 10) : Number.NaN;
    const retryAfterSeconds = Number.isFinite(parsedHeader) && parsedHeader > 0
      ? parsedHeader
      : typeof body?.retry_after === "number" && body.retry_after > 0
        ? body.retry_after
        : 60;
    return { status: "rate_limited", retryAfterSeconds };
  }

  if (response.status === 400) {
    return {
      status: "invalid_isbn",
      detail: body?.detail ?? "Invalid ISBN-13 check digit.",
    };
  }

  throw new Error(`Failed to record request (HTTP ${response.status}).`);
}
