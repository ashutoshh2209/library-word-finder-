import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { BookIndexPayload } from "../types";
import { fetchBookDetail, fetchBookIndex, requestBookIndex } from "./api";
import { clearIndexCache } from "./cache";

const SAMPLE_INDEX: BookIndexPayload = {
  schema_version: "1.0",
  normalizer_version: "1.0.0",
  ocr_version: "none",
  isbn13: "9780306406157",
  source_type: "synthetic_demo",
  license: "CC-BY-4.0",
  total_pages: 1,
  page_labels: ["1"],
  page_hashes: ["abc123"],
  page_token_counts: [10],
  terms: { algorithm: [[0, 2]] },
};

describe("api client", () => {
  beforeEach(async () => {
    await clearIndexCache();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("handles 200, 400, 403, and 404 on fetchBookDetail", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");

    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          isbn13: "9780306406157",
          title: "Demo",
          author: "Author",
          edition: null,
          total_pages: 1,
          source_type: "synthetic_demo",
          license: "CC-BY-4.0",
          coverage_tier: "full_index",
          commercial_allowed: true,
          index_url: "/api/books/9780306406157/index",
          schema_version: "1.0",
          normalizer_version: "1.0.0",
          ocr_version: "none",
          chapters: [],
          request_count: 0,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    const ok = await fetchBookDetail("978-0-306-40615-7");
    expect(ok.status).toBe("ok");

    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: "book_not_indexed",
          isbn13: "9780201633610",
          request_count: 3,
        }),
        { status: 404, headers: { "Content-Type": "application/json" } },
      ),
    );
    const missing = await fetchBookDetail("9780201633610");
    expect(missing).toEqual({
      status: "not_indexed",
      isbn13: "9780201633610",
      requestCount: 3,
    });

    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: "license_restricted_in_commercial_mode",
          isbn13: "9781861972712",
        }),
        { status: 403, headers: { "Content-Type": "application/json" } },
      ),
    );
    const restricted = await fetchBookDetail("9781861972712");
    expect(restricted).toEqual({
      status: "restricted",
      isbn13: "9781861972712",
    });

    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ error: "invalid_isbn13", detail: "bad check digit" }),
        { status: 400, headers: { "Content-Type": "application/json" } },
      ),
    );
    const invalid = await fetchBookDetail("9780306406150");
    expect(invalid.status).toBe("invalid_isbn");
  });

  it("caches index with ETag and reuses it on 304 Not Modified", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");

    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify(SAMPLE_INDEX), {
        status: 200,
        headers: {
          "Content-Type": "application/json",
          ETag: '"deadbeef"',
          "X-Index-Schema-Version": "1.0",
          "X-Normalizer-Version": "1.0.0",
        },
      }),
    );

    const first = await fetchBookIndex("9780306406157");
    expect(first.status).toBe("ok");
    if (first.status === "ok") {
      expect(first.fromCache).toBe(false);
      expect(first.etag).toBe('"deadbeef"');
      expect(first.index).toEqual(SAMPLE_INDEX);
    }

    fetchMock.mockResolvedValueOnce(
      new Response(null, {
        status: 304,
        headers: {
          ETag: '"deadbeef"',
          "X-Index-Schema-Version": "1.0",
          "X-Normalizer-Version": "1.0.0",
        },
      }),
    );

    const second = await fetchBookIndex("9780306406157");
    const secondCallInit = fetchMock.mock.calls[1]?.[1] as RequestInit | undefined;
    expect((secondCallInit?.headers as Record<string, string>)["If-None-Match"]).toBe(
      '"deadbeef"',
    );
    expect(second.status).toBe("ok");
    if (second.status === "ok") {
      expect(second.fromCache).toBe(true);
      expect(second.index).toEqual(SAMPLE_INDEX);
    }
  });

  it("handles 200 and 429 Retry-After on requestBookIndex", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");

    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          isbn13: "9780201633610",
          request_count: 2,
          status: "recorded",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    const recorded = await requestBookIndex("9780201633610");
    expect(recorded).toEqual({
      status: "recorded",
      isbn13: "9780201633610",
      requestCount: 2,
    });

    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ error: "rate_limit_exceeded", retry_after: 42 }),
        {
          status: 429,
          headers: {
            "Content-Type": "application/json",
            "Retry-After": "42",
          },
        },
      ),
    );
    const limited = await requestBookIndex("9780201633610");
    expect(limited).toEqual({ status: "rate_limited", retryAfterSeconds: 42 });
  });
});
