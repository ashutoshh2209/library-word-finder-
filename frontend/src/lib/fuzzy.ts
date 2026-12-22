import type { BookIndexPayload } from "../types";

const HARD_MAX_SUGGESTIONS = 3;

/**
 * Compute optimal string alignment (Damerau-Levenshtein) distance with early exit.
 * Returns `maxDistance + 1` as soon as the true distance must exceed `maxDistance`.
 */
export function damerauLevenshtein(
  a: string,
  b: string,
  maxDistance: number,
): number {
  const lenA = a.length;
  const lenB = b.length;
  if (Math.abs(lenA - lenB) > maxDistance) {
    return maxDistance + 1;
  }
  if (a === b) {
    return 0;
  }

  const dp: number[][] = Array.from({ length: lenA + 1 }, () =>
    new Array<number>(lenB + 1).fill(0),
  );
  for (let i = 0; i <= lenA; i += 1) {
    dp[i][0] = i;
  }
  for (let j = 0; j <= lenB; j += 1) {
    dp[0][j] = j;
  }

  for (let i = 1; i <= lenA; i += 1) {
    let rowMin = maxDistance + 1;
    for (let j = 1; j <= lenB; j += 1) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      let val = Math.min(
        dp[i - 1][j] + 1, // deletion
        dp[i][j - 1] + 1, // insertion
        dp[i - 1][j - 1] + cost, // substitution
      );
      if (
        i > 1 &&
        j > 1 &&
        a[i - 1] === b[j - 2] &&
        a[i - 2] === b[j - 1]
      ) {
        val = Math.min(val, dp[i - 2][j - 2] + 1); // adjacent transposition
      }
      dp[i][j] = val;
      if (val < rowMin) {
        rowMin = val;
      }
    }
    if (rowMin > maxDistance) {
      return maxDistance + 1;
    }
  }

  return dp[lenA][lenB];
}

/**
 * Return up to 3 closest index terms for a zero-hit normalized query token.
 * Suppressed for tokens of length <= 2 and exact matches.
 */
export function suggestSimilarTerms(
  index: BookIndexPayload,
  normalizedTerm: string,
  limit = HARD_MAX_SUGGESTIONS,
): string[] {
  const term = normalizedTerm.trim().toLowerCase();
  if (term.length <= 2) {
    return [];
  }
  if (Object.prototype.hasOwnProperty.call(index.terms, term)) {
    return [];
  }

  const maxDistance = term.length >= 5 ? 2 : 1;
  const maxItems = Math.max(0, Math.min(limit, HARD_MAX_SUGGESTIONS));
  if (maxItems === 0) {
    return [];
  }

  const candidates: Array<{ term: string; distance: number; totalHits: number }> = [];
  for (const [candidate, postings] of Object.entries(index.terms)) {
    if (Math.abs(candidate.length - term.length) > maxDistance) {
      continue;
    }
    const dist = damerauLevenshtein(term, candidate, maxDistance);
    if (dist <= maxDistance) {
      const totalHits = postings.reduce((acc, [, count]) => acc + count, 0);
      candidates.push({ term: candidate, distance: dist, totalHits });
    }
  }

  candidates.sort(
    (a, b) =>
      a.distance - b.distance ||
      b.totalHits - a.totalHits ||
      a.term.localeCompare(b.term),
  );
  return candidates.slice(0, maxItems).map((c) => c.term);
}
