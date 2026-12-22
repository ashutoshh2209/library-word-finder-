import type { BookIndexPayload } from "../types";
import { searchBookIndex, type SearchResult } from "./search";

export interface BookComparisonEntry {
  isbn13: string;
  result: SearchResult;
  pageCoveragePct: number;
  hitsPerPage: number;
}

export function compareBookQuery(
  index: BookIndexPayload,
  query: string,
): BookComparisonEntry {
  const result = searchBookIndex(index, query, {
    mode: "all",
    sortOrder: "frequency",
  });
  const totalPages = index.total_pages;
  const pageCoveragePct =
    totalPages > 0 ? (result.matchedPagesCount / totalPages) * 100 : 0;
  const hitsPerPage =
    totalPages > 0 ? result.totalOccurrences / totalPages : 0;

  return {
    isbn13: index.isbn13,
    result,
    pageCoveragePct,
    hitsPerPage,
  };
}
