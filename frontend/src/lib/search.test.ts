import { describe, expect, it } from "vitest";
import type { BookIndexPayload, Chapter } from "../types";
import { searchBookIndex } from "./search";

const SAMPLE_INDEX: BookIndexPayload = {
  schema_version: "1.0",
  normalizer_version: "1.0.0",
  ocr_version: "none",
  isbn13: "9780306406157",
  source_type: "synthetic_demo",
  license: "CC-BY-4.0",
  total_pages: 5,
  page_labels: ["i", "ii", "1", "2", "3"],
  page_hashes: ["h0", "h1", "h2", "h3", "h4"],
  page_token_counts: [50, 20, 100, 10, 40],
  terms: {
    algorithm: [
      [0, 1], // p. i
      [2, 4], // p. 1 (density 0.04)
      [3, 2], // p. 2 (density 0.20)
      [4, 2], // p. 3 (density 0.05)
    ],
    graph: [
      [2, 1], // p. 1
      [4, 3], // p. 3
    ],
  },
};

const SAMPLE_CHAPTERS: Chapter[] = [
  { title: "Foundations", start_page: 1, end_page: 2, order_idx: 0 },
  { title: "Graphs", start_page: 3, end_page: 3, order_idx: 1 },
];

describe("searchBookIndex", () => {
  it("handles single-term lookup with KPIs and Roman numeral labels", () => {
    const res = searchBookIndex(SAMPLE_INDEX, "Algorithms");
    expect(res.normalizedTerms).toEqual(["algorithm"]);
    expect(res.totalOccurrences).toBe(9);
    expect(res.matchedPagesCount).toBe(4);
    expect(res.peakPage).toEqual({ pageIdx: 2, pageLabel: "1", count: 4 });
    expect(res.hits.map((h) => h.pageLabel)).toEqual(["1", "2", "3", "i"]);
  });

  it("supports frequency, page, and density sorting", () => {
    const byFreq = searchBookIndex(SAMPLE_INDEX, "algorithm", { sortOrder: "frequency" });
    expect(byFreq.hits.map((h) => h.pageLabel)).toEqual(["1", "2", "3", "i"]);

    const byPage = searchBookIndex(SAMPLE_INDEX, "algorithm", { sortOrder: "page" });
    expect(byPage.hits.map((h) => h.pageLabel)).toEqual(["i", "1", "2", "3"]);

    const byDensity = searchBookIndex(SAMPLE_INDEX, "algorithm", { sortOrder: "density" });
    // p. 2 has 2/10 = 0.20, p. 3 has 2/40 = 0.05, p. 1 has 4/100 = 0.04, p. i has 1/50 = 0.02
    expect(byDensity.hits.map((h) => h.pageLabel)).toEqual(["2", "3", "1", "i"]);
  });

  it("supports multi-term all (AND) vs any (OR) modes", () => {
    const allRes = searchBookIndex(SAMPLE_INDEX, "algorithm graph", { mode: "all" });
    expect(allRes.hits.map((h) => h.pageLabel)).toEqual(["1", "3"]);
    expect(allRes.hits[0].termCounts).toEqual({ algorithm: 4, graph: 1 });
    expect(allRes.totalOccurrences).toBe(10);

    const anyRes = searchBookIndex(SAMPLE_INDEX, "algorithm graph", { mode: "any" });
    expect(anyRes.matchedPagesCount).toBe(4);
    expect(anyRes.totalOccurrences).toBe(13);

    const missingInAll = searchBookIndex(SAMPLE_INDEX, "algorithm nonexistent", {
      mode: "all",
    });
    expect(missingInAll.hits).toEqual([]);
    expect(missingInAll.totalOccurrences).toBe(0);
  });

  it("reports dropped stopwords and handles zero-match queries", () => {
    const stopwordOnly = searchBookIndex(SAMPLE_INDEX, "the and of");
    expect(stopwordOnly.normalizedTerms).toEqual([]);
    expect(stopwordOnly.droppedStopwords).toEqual(["the", "and", "of"]);
    expect(stopwordOnly.hits).toEqual([]);

    const withStopwords = searchBookIndex(SAMPLE_INDEX, "the algorithm");
    expect(withStopwords.droppedStopwords).toEqual(["the"]);
    expect(withStopwords.matchedPagesCount).toBe(4);
  });

  it("groups hits by chapter and puts Roman front matter in unmapped group", () => {
    const res = searchBookIndex(SAMPLE_INDEX, "algorithm", {
      sortOrder: "page",
      chapters: SAMPLE_CHAPTERS,
    });
    expect(res.chapterGroups.map((g) => g.title)).toEqual([
      "Front matter / Unmapped",
      "Foundations",
      "Graphs",
    ]);
    expect(res.chapterGroups[0].hits.map((h) => h.pageLabel)).toEqual(["i"]);
    expect(res.chapterGroups[1].hits.map((h) => h.pageLabel)).toEqual(["1", "2"]);
    expect(res.chapterGroups[1].totalCount).toBe(6);
    expect(res.chapterGroups[2].hits.map((h) => h.pageLabel)).toEqual(["3"]);
  });

  it("supports -term exclusion syntax across all/any modes and handles edge cases", () => {
    // Pages with algorithm: i, 1, 2, 3. Pages with graph: 1, 3.
    const excluded = searchBookIndex(SAMPLE_INDEX, "algorithm -graph");
    expect(excluded.normalizedTerms).toEqual(["algorithm"]);
    expect(excluded.excludedTerms).toEqual(["graph"]);
    expect(excluded.hits.map((h) => h.pageLabel)).toEqual(["2", "i"]);
    expect(excluded.totalOccurrences).toBe(3);

    // Works with inline-hyphen positive terms untouched
    const withHyphen = searchBookIndex(SAMPLE_INDEX, "algorithm -graphs");
    expect(withHyphen.excludedTerms).toEqual(["graph"]);
    expect(withHyphen.matchedPagesCount).toBe(2);

    // Pure-exclusion query never dumps every page of the book
    const pureNeg = searchBookIndex(SAMPLE_INDEX, "-algorithm");
    expect(pureNeg.normalizedTerms).toEqual([]);
    expect(pureNeg.excludedTerms).toEqual(["algorithm"]);
    expect(pureNeg.hits).toEqual([]);

    // Negated stopword is ignored cleanly without blocking matches
    const negStop = searchBookIndex(SAMPLE_INDEX, "algorithm -the");
    expect(negStop.excludedTerms).toEqual([]);
    expect(negStop.droppedStopwords).toEqual(["the"]);
    expect(negStop.matchedPagesCount).toBe(4);
  });
});
