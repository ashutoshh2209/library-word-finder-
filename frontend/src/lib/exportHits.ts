import type { PageHit } from "./search";

const FORMULA_PREFIX_RE = /^[=+\-@\t\r]/;

/**
 * Safely escape a CSV cell and neutralize spreadsheet formula injection
 * by prefixing cells beginning with =, +, -, @, tab, or CR with an apostrophe.
 */
export function escapeCsvCell(value: string | number): string {
  let str = String(value);
  if (FORMULA_PREFIX_RE.test(str)) {
    str = `'${str}`;
  }
  if (/[",\r\n]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

/** Serialize non-consumptive page hits to CSV (counts & labels only, no prose). */
export function hitsToCsv(hits: PageHit[]): string {
  const header = "printed_page_label,count,density,chapter";
  const rows = hits.map((hit) =>
    [
      escapeCsvCell(hit.pageLabel),
      escapeCsvCell(hit.count),
      escapeCsvCell(hit.density.toFixed(6)),
      escapeCsvCell(hit.chapterTitle ?? ""),
    ].join(","),
  );
  return [header, ...rows].join("\n");
}

/** Serialize non-consumptive page hits to JSON (counts & labels only, no prose). */
export function hitsToJson(
  isbn13: string,
  query: string,
  hits: PageHit[],
): string {
  return JSON.stringify(
    {
      isbn13,
      query,
      hits: hits.map((hit) => ({
        printed_page_label: hit.pageLabel,
        count: hit.count,
        density: Number(hit.density.toFixed(6)),
        chapter: hit.chapterTitle,
      })),
    },
    null,
    2,
  );
}

export function downloadTextFile(
  filename: string,
  content: string,
  mimeType: string,
): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
