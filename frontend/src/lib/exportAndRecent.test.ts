import { beforeEach, describe, expect, it } from "vitest";
import type { PageHit } from "./search";
import { escapeCsvCell, hitsToCsv, hitsToJson } from "./exportHits";
import {
  MAX_RECENT_SEARCHES,
  clearRecentSearches,
  getRecentSearches,
  recordRecentSearch,
} from "./recentSearches";

const SAMPLE_HITS: PageHit[] = [
  {
    pageIdx: 2,
    pageLabel: "1",
    count: 4,
    pageTokenCount: 100,
    density: 0.04,
    termCounts: { algorithm: 4 },
    chapterTitle: "=SUM(A1:A2)",
  },
  {
    pageIdx: 4,
    pageLabel: "3",
    count: 2,
    pageTokenCount: 50,
    density: 0.04,
    termCounts: { algorithm: 2 },
    chapterTitle: 'Graphs, "Trees" & Heaps',
  },
];

describe("exportHits", () => {
  it("neutralizes spreadsheet formula injection characters", () => {
    expect(escapeCsvCell("=SUM(A1:A2)")).toBe("'=SUM(A1:A2)");
    expect(escapeCsvCell("+cmd|' /C calc'!A0")).toBe("'+cmd|' /C calc'!A0");
    expect(escapeCsvCell("-10")).toBe("'-10");
    expect(escapeCsvCell("@HYPERLINK")).toBe("'@HYPERLINK");
    expect(escapeCsvCell('a, "b"')).toBe('"a, ""b"""');
  });

  it("exports strictly count-only CSV and JSON with no prose fields", () => {
    const csv = hitsToCsv(SAMPLE_HITS);
    const lines = csv.split("\n");
    expect(lines[0]).toBe("printed_page_label,count,density,chapter");
    expect(lines[1]).toBe("1,4,0.040000,'=SUM(A1:A2)");
    expect(lines[2]).toBe('3,2,0.040000,"Graphs, ""Trees"" & Heaps"');

    const json = JSON.parse(hitsToJson("9780306406157", "algorithm", SAMPLE_HITS));
    expect(Object.keys(json.hits[0]).sort()).toEqual([
      "chapter",
      "count",
      "density",
      "printed_page_label",
    ]);
  });
});

describe("recentSearches", () => {
  const isbn = "9780306406157";

  beforeEach(() => {
    clearRecentSearches(isbn);
  });

  it("deduplicates case-insensitively and caps at MAX_RECENT_SEARCHES", () => {
    for (let i = 1; i <= 8; i += 1) {
      recordRecentSearch(isbn, `term-${i}`);
    }
    const items = getRecentSearches(isbn);
    expect(items).toHaveLength(MAX_RECENT_SEARCHES);
    expect(items[0]).toBe("term-8");
    expect(items[items.length - 1]).toBe("term-3");

    // Re-recording an older term moves it to front without duplicating
    const updated = recordRecentSearch(isbn, "TERM-4");
    expect(updated[0]).toBe("TERM-4");
    expect(updated).toHaveLength(MAX_RECENT_SEARCHES);
    expect(updated.filter((t) => t.toLowerCase() === "term-4")).toHaveLength(1);

    clearRecentSearches(isbn);
    expect(getRecentSearches(isbn)).toEqual([]);
  });
});
