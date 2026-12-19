/** Non-consumptive index payload matching docs/INDEX_CONTRACT.md (v1.0). */
export interface BookIndexPayload {
  schema_version: string;
  normalizer_version: string;
  ocr_version: string;
  isbn13: string;
  source_type: string;
  license: string;
  total_pages: number;
  page_labels: string[];
  page_hashes: string[];
  page_token_counts: number[];
  /** Inverted index: normalized term -> sorted list of [page_idx, count] pairs. */
  terms: Record<string, [number, number][]>;
}

export type CoverageTier = "full_index" | "metadata_only" | "requested";

export interface Chapter {
  title: string;
  start_page: number;
  end_page: number;
  order_idx: number;
}

export interface BookSummary {
  isbn13: string;
  title: string;
  author: string;
  edition: string | null;
  total_pages: number | null;
  source_type: string;
  license: string;
  coverage_tier: CoverageTier | string;
  commercial_allowed: boolean;
  index_url: string | null;
}

export interface BookDetail extends BookSummary {
  schema_version: string | null;
  normalizer_version: string | null;
  ocr_version: string | null;
  chapters: Chapter[];
  request_count: number;
}

export interface IndexRequestResponse {
  isbn13: string;
  request_count: number;
  status: string;
}

export interface ApiErrorBody {
  error: string;
  isbn13?: string;
  request_count?: number;
  retry_after?: number;
  detail?: string;
}

export type BookLookupResult =
  | { status: "ok"; book: BookDetail }
  | { status: "not_indexed"; isbn13: string; requestCount: number }
  | { status: "restricted"; isbn13: string }
  | { status: "invalid_isbn"; isbn13: string; detail: string };

export type IndexFetchResult =
  | {
      status: "ok";
      index: BookIndexPayload;
      etag: string | null;
      schemaVersion: string | null;
      normalizerVersion: string | null;
      fromCache: boolean;
    }
  | { status: "restricted"; isbn13: string }
  | { status: "not_found"; isbn13: string }
  | { status: "invalid_isbn"; isbn13: string; detail: string };

export type RequestBookResult =
  | { status: "recorded"; isbn13: string; requestCount: number }
  | { status: "rate_limited"; retryAfterSeconds: number }
  | { status: "invalid_isbn"; detail: string };
