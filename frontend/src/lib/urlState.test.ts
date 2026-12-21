import { describe, expect, it } from "vitest";
import { parseUrlState, serializeUrlState } from "./urlState";

describe("urlState helpers", () => {
  it("round-trips valid isbn, query, sort, and mode", () => {
    const encoded = serializeUrlState({
      isbn: "978-0-306-40615-7",
      q: "algorithm graph",
      sort: "density",
      mode: "any",
    });
    expect(encoded).toBe("?isbn=9780306406157&q=algorithm+graph&sort=density&mode=any");
    expect(parseUrlState(encoded)).toEqual({
      isbn: "9780306406157",
      q: "algorithm graph",
      sort: "density",
      mode: "any",
    });
  });

  it("omits default sort, default mode, and empty query", () => {
    expect(
      serializeUrlState({
        isbn: "9780306406157",
        q: "   ",
        sort: "frequency",
        mode: "all",
      }),
    ).toBe("?isbn=9780306406157");
    expect(
      serializeUrlState({ isbn: null, q: "ignored", sort: "page", mode: "any" }),
    ).toBe("");
  });

  it("rejects invalid ISBNs, sorts, and modes gracefully", () => {
    expect(
      parseUrlState("?isbn=9780306406150&q=test&sort=bogus&mode=xor"),
    ).toEqual({
      isbn: null,
      q: "test",
      sort: "frequency",
      mode: "all",
    });
    expect(parseUrlState("")).toEqual({
      isbn: null,
      q: "",
      sort: "frequency",
      mode: "all",
    });
  });
});
