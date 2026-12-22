import { describe, expect, it } from "vitest";
import type { BookIndexPayload } from "../types";
import { damerauLevenshtein, suggestSimilarTerms } from "./fuzzy";

const INDEX: BookIndexPayload = {
  schema_version: "1.0",
  normalizer_version: "1.0.0",
  ocr_version: "none",
  isbn13: "9780306406157",
  source_type: "synthetic_demo",
  license: "CC-BY-4.0",
  total_pages: 3,
  page_labels: ["1", "2", "3"],
  page_hashes: ["h0", "h1", "h2"],
  page_token_counts: [10, 10, 10],
  terms: {
    algorithm: [[0, 5]],
    graph: [[1, 4]],
    grasp: [[2, 1]],
    grade: [[2, 2]],
    graft: [[2, 3]],
    grain: [[2, 1]],
    cache: [[0, 2]],
  },
};

describe("fuzzy typo suggestions", () => {
  it("computes bounded Damerau-Levenshtein distance including transpositions", () => {
    expect(damerauLevenshtein("algoritm", "algorithm", 2)).toBe(1);
    expect(damerauLevenshtein("grpah", "graph", 2)).toBe(1);
    expect(damerauLevenshtein("grpha", "graph", 2)).toBe(2);
    expect(damerauLevenshtein("xyz", "algorithm", 2)).toBe(3);
  });

  it("suggests typo and transposition corrections ranked by distance and hits", () => {
    expect(suggestSimilarTerms(INDEX, "algoritm")).toEqual(["algorithm"]);
    expect(suggestSimilarTerms(INDEX, "grpha")).toEqual(["graph"]);
    expect(suggestSimilarTerms(INDEX, "cahce")).toEqual(["cache"]);
  });

  it("caps suggestions at 3 even when many candidates match", () => {
    const suggestions = suggestSimilarTerms(INDEX, "graxx", 10);
    expect(suggestions.length).toBeLessThanOrEqual(3);
  });

  it("suppresses short queries and returns empty on exact matches", () => {
    expect(suggestSimilarTerms(INDEX, "gr")).toEqual([]);
    expect(suggestSimilarTerms(INDEX, "a")).toEqual([]);
    expect(suggestSimilarTerms(INDEX, "algorithm")).toEqual([]);
  });
});
