import { describe, expect, it } from "vitest";
import { extractIsbnFromScan, isValidIsbn13, normalizeIsbn13 } from "./isbn";

describe("isbn utilities", () => {
  it("normalizes hyphens and spaces", () => {
    expect(normalizeIsbn13("978-0-306-40615-7")).toBe("9780306406157");
    expect(normalizeIsbn13(" 978 0 13 110362 7 ")).toBe("9780131103627");
  });

  it("validates ISBN-13 check digits accurately", () => {
    expect(isValidIsbn13("9780306406157")).toBe(true);
    expect(isValidIsbn13("978-0-13-110362-7")).toBe(true);
    expect(isValidIsbn13("9780201633610")).toBe(true);
    expect(isValidIsbn13("9780306406150")).toBe(false);
    expect(isValidIsbn13("978030640615")).toBe(false);
    expect(isValidIsbn13("978030640615X")).toBe(false);
    expect(isValidIsbn13("")).toBe(false);
  });

  it("extracts ISBN-13 from plain barcodes, URLs, and text", () => {
    expect(extractIsbnFromScan("9780306406157")).toBe("9780306406157");
    expect(extractIsbnFromScan("978-0-13-110362-7")).toBe("9780131103627");
    expect(
      extractIsbnFromScan("https://library.example/find?isbn=9780306406157&ref=qr"),
    ).toBe("9780306406157");
    expect(extractIsbnFromScan("https://library.example/books/9780131103627")).toBe(
      "9780131103627",
    );
    expect(extractIsbnFromScan("ISBN: 978-0-201-63361-0")).toBe("9780201633610");
    expect(extractIsbnFromScan("https://example.com/no-isbn-here")).toBeNull();
    expect(extractIsbnFromScan("9780306406150")).toBeNull();
  });
});
