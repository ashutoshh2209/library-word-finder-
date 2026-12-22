"""Compact binary delta-gap (.idx.bin) codec for non-consumptive book indexes.

Wire format (little-endian, frequency-only):
    - Magic bytes: ``b"BIX1"`` (4 bytes)
    - Format version: ``uint8`` (``1``)
    - Metadata length: ``uint32`` LE, followed by compact UTF-8 JSON containing
      all top-level contract fields except ``terms``.
    - Term count: unsigned LEB128 varint
    - For each sorted term:
        - Term byte length: unsigned LEB128 varint + UTF-8 bytes
        - Posting count: unsigned LEB128 varint
        - Postings: sequence of ``(page_delta, count)`` unsigned LEB128 varints
          where ``page_delta = page_idx - prev_page_idx`` (``prev_page_idx`` starts at 0).
"""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

from indexer.build_index import validate_index_payload

MAGIC = b"BIX1"
CODEC_VERSION = 1

_METADATA_KEYS = (
    "schema_version",
    "normalizer_version",
    "ocr_version",
    "isbn13",
    "source_type",
    "license",
    "total_pages",
    "page_labels",
    "page_hashes",
    "page_token_counts",
)


def _encode_varint(value: int, out: bytearray) -> None:
    if value < 0:
        raise ValueError(f"Varint requires non-negative integer, got {value}.")
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return


def _decode_varint(buf: bytes | memoryview, offset: int) -> tuple[int, int]:
    shift = 0
    result = 0
    length = len(buf)
    while True:
        if offset >= length:
            raise ValueError("Truncated binary index stream while reading varint.")
        byte = buf[offset]
        offset += 1
        result |= (byte & 0x7F) << shift
        if (byte & 0x80) == 0:
            return result, offset
        shift += 7
        if shift > 63:
            raise ValueError("Varint overflow in binary index stream.")


def encode_index_bin(payload: dict[str, Any]) -> bytes:
    """Validate and encode a contract payload dict into ``.idx.bin`` bytes."""
    validate_index_payload(payload)

    metadata = {key: payload[key] for key in _METADATA_KEYS}
    meta_bytes = json.dumps(metadata, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    out = bytearray()
    out.extend(MAGIC)
    out.append(CODEC_VERSION)
    out.extend(struct.pack("<I", len(meta_bytes)))
    out.extend(meta_bytes)

    terms: dict[str, list[list[int]]] = payload["terms"]
    sorted_keys = sorted(terms.keys())
    _encode_varint(len(sorted_keys), out)

    for term in sorted_keys:
        term_bytes = term.encode("utf-8")
        _encode_varint(len(term_bytes), out)
        out.extend(term_bytes)

        postings = terms[term]
        _encode_varint(len(postings), out)
        prev_page_idx = 0
        for page_idx, count in postings:
            delta = page_idx - prev_page_idx
            _encode_varint(delta, out)
            _encode_varint(count, out)
            prev_page_idx = page_idx

    return bytes(out)


def decode_index_bin(data: bytes) -> dict[str, Any]:
    """Decode and strictly validate ``.idx.bin`` bytes back into a contract dict."""
    if len(data) < 9:
        raise ValueError("Truncated binary index: shorter than header.")
    if data[:4] != MAGIC:
        raise ValueError(f"Invalid binary index magic bytes: expected {MAGIC!r}.")
    version = data[4]
    if version != CODEC_VERSION:
        raise ValueError(
            f"Unsupported binary index codec version {version} (expected {CODEC_VERSION})."
        )

    (meta_len,) = struct.unpack_from("<I", data, 5)
    offset = 9
    if offset + meta_len > len(data):
        raise ValueError("Truncated binary index: metadata exceeds stream length.")

    try:
        metadata = json.loads(data[offset : offset + meta_len].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid metadata JSON in binary index: {exc}") from exc
    if not isinstance(metadata, dict):
        raise ValueError("Binary index metadata must be a JSON object.")
    offset += meta_len

    term_count, offset = _decode_varint(data, offset)
    terms: dict[str, list[list[int]]] = {}
    for _ in range(term_count):
        term_len, offset = _decode_varint(data, offset)
        if offset + term_len > len(data):
            raise ValueError("Truncated binary index: term exceeds stream length.")
        try:
            term = data[offset : offset + term_len].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"Invalid UTF-8 term in binary index: {exc}") from exc
        offset += term_len

        posting_count, offset = _decode_varint(data, offset)
        postings: list[list[int]] = []
        prev_page_idx = 0
        for _ in range(posting_count):
            delta, offset = _decode_varint(data, offset)
            count, offset = _decode_varint(data, offset)
            page_idx = prev_page_idx + delta
            postings.append([page_idx, count])
            prev_page_idx = page_idx
        terms[term] = postings

    if offset != len(data):
        raise ValueError(
            f"Unexpected trailing bytes in binary index ({len(data) - offset} bytes)."
        )

    payload: dict[str, Any] = {**metadata, "terms": terms}
    validate_index_payload(payload)
    return payload


def write_index_bin(payload: dict[str, Any], output_path: Path) -> int:
    """Encode ``payload`` to ``output_path`` and return written byte count."""
    raw = encode_index_bin(payload)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(raw)
    return len(raw)


def read_index_bin(input_path: Path) -> dict[str, Any]:
    """Read and decode a ``.idx.bin`` file from disk."""
    return decode_index_bin(Path(input_path).read_bytes())
