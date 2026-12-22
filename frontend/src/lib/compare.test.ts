import { describe, expect, it } from "vitest";
import type { BookIndexPayload } from "../types";
import { compareBookQuery } from "./compare";

const BOOK_A: BookIndexPayload = {
  schema_version: "1.0",
  normalizer_version: "1.0.0",
  ocr_version: "none",
  isbn13: "9780306406157",
  source_type: "synthetic_demo",
  license: "CC-BY-4.0",
  total_pages: 4,
  page_labels: ["1", "2", "3", "4"],
  page_hashes: ["h0", "h1", "h2", "h3"],
  page_token_counts: [50, 50, 50, 50],
  terms: {
    algorithm: [
      [0, 3],
      [2, 1],
    ],
  },
};

describe("compareBookQuery", () => {
  it("computes coverage percentage and hits per page accurately", () => {
    const entry = compareBookQuery(BOOK_A, "Algorithms");
    expect(entry.result.totalOccurrences).toBe(4);
    expect(entry.result.matchedPagesCount).toBe(2);
    expect(entry.pageCoveragePct).toBeCloseTo(50.0);
    expect(entry.hitsPerPage).toBeCloseTo(1.0);
  });

  it("handles zero-match queries safely", () => {
    const entry = compareBookQuery(BOOK_A, "nonexistent");
    expect(entry.result.totalOccurrences).toBe(0);
    expect(entry.result.matchedPagesCount).toBe(0);
    expect(entry.pageCoveragePct).toBe(0);
    expect(entry.hitsPerPage).toBe(0);
  });
});
