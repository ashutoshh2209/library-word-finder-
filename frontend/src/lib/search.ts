import type { BookIndexPayload, Chapter } from "../types";
import { normalizeWithDetails } from "./normalize";

export type SearchMode = "all" | "any";
export type SortOrder = "frequency" | "page" | "density";

export interface PageHit {
  pageIdx: number;
  pageLabel: string;
  count: number;
  pageTokenCount: number;
  density: number;
  termCounts: Record<string, number>;
  chapterTitle: string | null;
}

export interface PeakPageInfo {
  pageIdx: number;
  pageLabel: string;
  count: number;
}

export interface ChapterGroup {
  key: string;
  title: string;
  startPage: number | null;
  endPage: number | null;
  totalCount: number;
  hits: PageHit[];
}

export interface SearchResult {
  rawQuery: string;
  normalizedTerms: string[];
  matchedQueryTerms: string[];
  droppedStopwords: string[];
  mode: SearchMode;
  sortOrder: SortOrder;
  totalOccurrences: number;
  matchedPagesCount: number;
  peakPage: PeakPageInfo | null;
  hits: PageHit[];
  chapterGroups: ChapterGroup[];
}

export interface SearchOptions {
  mode?: SearchMode;
  sortOrder?: SortOrder;
  chapters?: Chapter[];
}

const NUMERIC_LABEL_RE = /^\d+$/;
const UNMAPPED_KEY = "__unmapped__";
const UNMAPPED_TITLE = "Front matter / Unmapped";

function findChapterForLabel(
  pageLabel: string,
  sortedChapters: Chapter[],
): Chapter | null {
  if (sortedChapters.length === 0 || !NUMERIC_LABEL_RE.test(pageLabel.trim())) {
    return null;
  }
  const pageNum = Number.parseInt(pageLabel.trim(), 10);
  for (const ch of sortedChapters) {
    if (pageNum >= ch.start_page && pageNum <= ch.end_page) {
      return ch;
    }
  }
  return null;
}

function sortHits(hits: PageHit[], sortOrder: SortOrder): PageHit[] {
  const copy = [...hits];
  if (sortOrder === "page") {
    copy.sort((a, b) => a.pageIdx - b.pageIdx);
  } else if (sortOrder === "density") {
    copy.sort(
      (a, b) =>
        b.density - a.density || b.count - a.count || a.pageIdx - b.pageIdx,
    );
  } else {
    copy.sort((a, b) => b.count - a.count || a.pageIdx - b.pageIdx);
  }
  return copy;
}

function buildChapterGroups(
  hits: PageHit[],
  sortedChapters: Chapter[],
): ChapterGroup[] {
  if (sortedChapters.length === 0 || hits.length === 0) {
    return [];
  }

  const groupMap = new Map<string, ChapterGroup>();

  for (const hit of hits) {
    const chapter = findChapterForLabel(hit.pageLabel, sortedChapters);
    const key = chapter ? `ch-${chapter.order_idx}-${chapter.title}` : UNMAPPED_KEY;
    const existing = groupMap.get(key);
    if (existing) {
      existing.totalCount += hit.count;
      existing.hits.push(hit);
    } else {
      groupMap.set(key, {
        key,
        title: chapter ? chapter.title : UNMAPPED_TITLE,
        startPage: chapter ? chapter.start_page : null,
        endPage: chapter ? chapter.end_page : null,
        totalCount: hit.count,
        hits: [hit],
      });
    }
  }

  const orderedGroups: ChapterGroup[] = [];
  const unmapped = groupMap.get(UNMAPPED_KEY);
  if (unmapped) {
    orderedGroups.push(unmapped);
  }
  for (const ch of sortedChapters) {
    const key = `ch-${ch.order_idx}-${ch.title}`;
    const group = groupMap.get(key);
    if (group) {
      orderedGroups.push(group);
    }
  }
  return orderedGroups;
}

export function searchBookIndex(
  index: BookIndexPayload,
  rawQuery: string,
  options: SearchOptions = {},
): SearchResult {
  const mode: SearchMode = options.mode ?? "all";
  const sortOrder: SortOrder = options.sortOrder ?? "frequency";
  const sortedChapters = [...(options.chapters ?? [])].sort(
    (a, b) => a.order_idx - b.order_idx,
  );

  const { tokens, droppedStopwords } = normalizeWithDetails(rawQuery);
  const uniqueTerms = [...new Set(tokens)];

  if (uniqueTerms.length === 0) {
    return {
      rawQuery,
      normalizedTerms: [],
      matchedQueryTerms: [],
      droppedStopwords,
      mode,
      sortOrder,
      totalOccurrences: 0,
      matchedPagesCount: 0,
      peakPage: null,
      hits: [],
      chapterGroups: [],
    };
  }

  const matchedQueryTerms: string[] = [];
  const pageTermCounts = new Map<number, Record<string, number>>();

  for (const term of uniqueTerms) {
    const postings = Object.prototype.hasOwnProperty.call(index.terms, term)
      ? index.terms[term]
      : undefined;
    if (!postings || postings.length === 0) {
      continue;
    }
    matchedQueryTerms.push(term);
    for (const [pageIdx, count] of postings) {
      if (pageIdx < 0 || pageIdx >= index.total_pages || count <= 0) {
        continue;
      }
      let entry = pageTermCounts.get(pageIdx);
      if (!entry) {
        entry = {};
        pageTermCounts.set(pageIdx, entry);
      }
      entry[term] = (entry[term] ?? 0) + count;
    }
  }

  // In "all" (AND) mode, if any unique query term is absent from the index, 0 pages match.
  if (mode === "all" && matchedQueryTerms.length < uniqueTerms.length) {
    return {
      rawQuery,
      normalizedTerms: uniqueTerms,
      matchedQueryTerms,
      droppedStopwords,
      mode,
      sortOrder,
      totalOccurrences: 0,
      matchedPagesCount: 0,
      peakPage: null,
      hits: [],
      chapterGroups: [],
    };
  }

  const hits: PageHit[] = [];
  for (const [pageIdx, termCounts] of pageTermCounts.entries()) {
    if (mode === "all" && Object.keys(termCounts).length < uniqueTerms.length) {
      continue;
    }
    const count = Object.values(termCounts).reduce((acc, n) => acc + n, 0);
    const pageLabel = index.page_labels[pageIdx] ?? String(pageIdx + 1);
    const pageTokenCount = index.page_token_counts[pageIdx] ?? 0;
    const density = pageTokenCount > 0 ? count / pageTokenCount : 0;
    const chapter = findChapterForLabel(pageLabel, sortedChapters);

    hits.push({
      pageIdx,
      pageLabel,
      count,
      pageTokenCount,
      density,
      termCounts,
      chapterTitle: chapter ? chapter.title : null,
    });
  }

  const sortedHits = sortHits(hits, sortOrder);
  const totalOccurrences = sortedHits.reduce((acc, h) => acc + h.count, 0);

  let peakPage: PeakPageInfo | null = null;
  for (const hit of sortedHits) {
    if (
      peakPage === null ||
      hit.count > peakPage.count ||
      (hit.count === peakPage.count && hit.pageIdx < peakPage.pageIdx)
    ) {
      peakPage = {
        pageIdx: hit.pageIdx,
        pageLabel: hit.pageLabel,
        count: hit.count,
      };
    }
  }

  return {
    rawQuery,
    normalizedTerms: uniqueTerms,
    matchedQueryTerms,
    droppedStopwords,
    mode,
    sortOrder,
    totalOccurrences,
    matchedPagesCount: sortedHits.length,
    peakPage,
    hits: sortedHits,
    chapterGroups: buildChapterGroups(sortedHits, sortedChapters),
  };
}
