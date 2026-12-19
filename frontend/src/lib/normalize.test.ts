import { describe, expect, it } from "vitest";
import rawVectors from "../../../shared/norm_test_cases.json";
import {
  NORMALIZER_VERSION,
  normalizeQuery,
  normalizeText,
  normalizeWithDetails,
} from "./normalize";

interface NormVector {
  input: string;
  expected_tokens: string[];
  note: string;
}

const vectors = rawVectors as NormVector[];

describe("normalize parity with Python indexer", () => {
  it("matches NORMALIZER_VERSION constant", () => {
    expect(NORMALIZER_VERSION).toBe("1.0.0");
  });

  it("loads all shared normalization test vectors", () => {
    expect(vectors.length).toBeGreaterThanOrEqual(15);
  });

  it.each(vectors)("$note", ({ input, expected_tokens }) => {
    expect(normalizeText(input)).toEqual(expected_tokens);
    expect(normalizeQuery(input)).toEqual(expected_tokens);
  });

  it("tracks dropped stopwords for UI feedback", () => {
    const details = normalizeWithDetails("The quick and the brown fox");
    expect(details.tokens).toEqual(["quick", "brown", "fox"]);
    expect(details.droppedStopwords).toEqual(["the", "and"]);
  });

  it("respects dropPureDigits option", () => {
    expect(normalizeText("HTTP 404 error")).toEqual(["http", "error"]);
    expect(normalizeText("HTTP 404 error", false)).toEqual(["http", "404", "error"]);
  });
});
