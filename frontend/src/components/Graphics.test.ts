import { describe, expect, it } from "vitest";
import { getJacketStyle } from "./Graphics";

const HEX_COLOR_RE = /^#[0-9A-Fa-f]{6}$/;

describe("Graphics deterministic jacket helpers", () => {
  it("returns identical jacket styling for the same ISBN-13", () => {
    const a = getJacketStyle("9780306406157");
    const b = getJacketStyle("9780306406157");
    expect(a).toEqual(b);
  });

  it("produces valid hex colors and glyph variants in [0, 4]", () => {
    const sampleIsbns = [
      "9780306406157",
      "9781861972712",
      "9780131103627",
      "9780201633610",
      "9780262033848",
    ];
    const backgrounds = new Set<string>();
    for (const isbn of sampleIsbns) {
      const jacket = getJacketStyle(isbn);
      expect(jacket.bg).toMatch(HEX_COLOR_RE);
      expect(jacket.spine).toMatch(HEX_COLOR_RE);
      expect(jacket.foil).toMatch(HEX_COLOR_RE);
      expect(jacket.glyphVariant).toBeGreaterThanOrEqual(0);
      expect(jacket.glyphVariant).toBeLessThanOrEqual(4);
      backgrounds.add(jacket.bg);
    }
    expect(backgrounds.size).toBeGreaterThanOrEqual(3);
  });
});
