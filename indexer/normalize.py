"""Deterministic text and query normalization shared across index & query time.

Inline-hyphen rule:
    Line-end hyphens (e.g., ``multi-\\nthreaded``) are already rejoined in
    ``indexer.clean.clean_text``. Inline hyphens on the same line (e.g.,
    ``read-only``, ``client-server``) are **split on the hyphen** into separate
    tokens before stopword filtering and stemming. This keeps index-time and
    query-time tokenization simple and easy to replicate in TypeScript.
"""

from __future__ import annotations

import re
import unicodedata

import snowballstemmer

NORMALIZER_VERSION = "1.0.0"

STOPWORDS: frozenset[str] = frozenset(
    {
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
    }
)

# Protected technical tokens preserved lowercased without symbol stripping or stemming.
PROTECTED_TOKENS: frozenset[str] = frozenset({"c++", "c#", ".net", "tcp/ip"})

# Longest-first alternation so multi-char technical tokens match before plain words.
_PROTECTED_ALTERNATION = "|".join(
    re.escape(tok) for tok in sorted(PROTECTED_TOKENS, key=len, reverse=True)
)
_TOKEN_RE = re.compile(
    rf"(?<![a-z0-9])(?P<protected>{_PROTECTED_ALTERNATION})(?:['’]s)?(?![a-z0-9])"
    r"|(?P<word>[a-z0-9]+)(?:['’]s\b)?"
)

# Single module-level reusable Snowball English stemmer.
_STEMMER = snowballstemmer.stemmer("english")


def normalize_text(text: str, drop_pure_digits: bool = True) -> list[str]:
    """Normalize raw text into deterministic stemmed tokens.

    Pipeline:
        1. Unicode NFKC normalization and lowercasing.
        2. Single-pass regex matching protected technical tokens first, then
           standard alphanumeric word tokens (stripping trailing ``'s`` / ``’s``
           possessives and splitting on inline hyphens).
        3. Drop stopwords, empty tokens, 1-char non-protected tokens, and
           optionally pure digit tokens.
        4. Stem remaining non-protected tokens with Snowball English.
    """
    lowered = unicodedata.normalize("NFKC", text).lower()
    tokens: list[str] = []

    for match in _TOKEN_RE.finditer(lowered):
        protected = match.group("protected")
        if protected is not None:
            tokens.append(protected)
            continue

        word = match.group("word")
        if not word or len(word) < 2:
            continue
        if drop_pure_digits and word.isdigit():
            continue
        if word in STOPWORDS:
            continue
        tokens.append(_STEMMER.stemWord(word))

    return tokens


def normalize_query(query: str, drop_pure_digits: bool = True) -> list[str]:
    """Normalize a user search query using the exact index-time pipeline."""
    return normalize_text(query, drop_pure_digits=drop_pure_digits)
