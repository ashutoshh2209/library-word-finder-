/**
 * Deterministic text and query normalization mirroring `indexer/normalize.py`.
 *
 * Inline-hyphen rule:
 *   Inline hyphens on the same line (e.g., `read-only`, `client-server`) are
 *   split on the hyphen into separate tokens before stopword filtering and
 *   stemming so index-time and query-time tokenization stay identical.
 */

import * as snowballNamespace from "snowball-stemmers";

export const NORMALIZER_VERSION = "1.0.0";

export const STOPWORDS: ReadonlySet<string> = new Set([
  "a",
  "an",
  "and",
  "are",
  "as",
  "at",
  "be",
  "been",
  "being",
  "but",
  "by",
  "can",
  "could",
  "did",
  "do",
  "does",
  "for",
  "from",
  "had",
  "has",
  "have",
  "he",
  "her",
  "here",
  "him",
  "his",
  "how",
  "if",
  "in",
  "into",
  "is",
  "it",
  "its",
  "may",
  "might",
  "more",
  "most",
  "must",
  "no",
  "not",
  "of",
  "on",
  "only",
  "or",
  "other",
  "our",
  "out",
  "over",
  "shall",
  "she",
  "should",
  "so",
  "some",
  "such",
  "than",
  "that",
  "the",
  "their",
  "them",
  "then",
  "there",
  "these",
  "they",
  "this",
  "those",
  "to",
  "too",
  "under",
  "up",
  "very",
  "was",
  "we",
  "were",
  "what",
  "when",
  "where",
  "which",
  "while",
  "who",
  "whom",
  "why",
  "will",
  "with",
  "would",
  "you",
  "your",
]);

export const PROTECTED_TOKENS: ReadonlySet<string> = new Set([
  "c++",
  "c#",
  ".net",
  "tcp/ip",
]);

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

const PROTECTED_ALTERNATION = [...PROTECTED_TOKENS]
  .sort((a, b) => b.length - a.length)
  .map(escapeRegExp)
  .join("|");

const TOKEN_RE = new RegExp(
  `(?<![a-z0-9])(?<protected>${PROTECTED_ALTERNATION})(?:['’]s)?(?![a-z0-9])|(?<word>[a-z0-9]+)(?:['’]s\\b)?`,
  "g",
);

const PURE_DIGITS_RE = /^\d+$/;

const createStemmer =
  snowballNamespace.newStemmer ?? snowballNamespace.default?.newStemmer;

if (!createStemmer) {
  throw new Error("Failed to initialize snowball-stemmers module.");
}

const ENGLISH_STEMMER = createStemmer("english");

export interface NormalizationDetails {
  tokens: string[];
  droppedStopwords: string[];
}

export function normalizeWithDetails(
  text: string,
  dropPureDigits = true,
): NormalizationDetails {
  const lowered = text.normalize("NFKC").toLowerCase();
  const tokens: string[] = [];
  const droppedStopwords: string[] = [];
  const seenStopwords = new Set<string>();

  TOKEN_RE.lastIndex = 0;
  for (const match of lowered.matchAll(TOKEN_RE)) {
    const protectedTok = match.groups?.protected;
    if (protectedTok !== undefined) {
      tokens.push(protectedTok);
      continue;
    }

    const word = match.groups?.word;
    if (!word) {
      continue;
    }
    if (STOPWORDS.has(word)) {
      if (word.length >= 2 && !seenStopwords.has(word)) {
        seenStopwords.add(word);
        droppedStopwords.push(word);
      } else if (word.length === 1 && !seenStopwords.has(word)) {
        seenStopwords.add(word);
        droppedStopwords.push(word);
      }
      continue;
    }
    if (word.length < 2) {
      continue;
    }
    if (dropPureDigits && PURE_DIGITS_RE.test(word)) {
      continue;
    }
    tokens.push(ENGLISH_STEMMER.stem(word));
  }

  return { tokens, droppedStopwords };
}

export function normalizeText(text: string, dropPureDigits = true): string[] {
  return normalizeWithDetails(text, dropPureDigits).tokens;
}

export function normalizeQuery(query: string, dropPureDigits = true): string[] {
  return normalizeText(query, dropPureDigits);
}
