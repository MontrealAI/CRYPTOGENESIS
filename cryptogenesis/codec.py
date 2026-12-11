"""Bounded, deterministic wire encoding for the CRYPTOGENESIS v1 protocol.

This deliberately small JSON profile excludes floating point and non-ASCII
strings. It is not advertised as an implementation of RFC 8785.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

MAX_BYTES = 2 * 1024 * 1024
MAX_DEPTH = 24
MAX_ITEMS = 20_000
MAX_STRING = 262_144
MAX_INT = 2**63 - 1


class CodecError(ValueError):
    """A value is outside the bounded protocol JSON profile."""


def _validate(value: Any, depth: int = 0, budget: list[int] | None = None) -> None:
    if budget is None:
        budget = [MAX_ITEMS]
    budget[0] -= 1
    if budget[0] < 0 or depth > MAX_DEPTH:
        raise CodecError("JSON structure exceeds protocol limits")
    kind = type(value)
    if value is None or kind is bool:
        return
    if kind is int:
        if not -MAX_INT <= value <= MAX_INT:
            raise CodecError("integer exceeds the signed 63-bit magnitude limit")
        return
    if kind is str:
        if len(value) > MAX_STRING or not value.isascii():
            raise CodecError("protocol strings must be bounded ASCII")
        return
    if kind is list:
        for item in value:
            _validate(item, depth + 1, budget)
        return
    if kind is dict:
        for key, item in value.items():
            if type(key) is not str:
                raise CodecError("JSON object keys must be strings")
            _validate(key, depth + 1, budget)
            _validate(item, depth + 1, budget)
        return
    raise CodecError("unsupported JSON value type")


def canonical(value: Any, *, max_bytes: int = MAX_BYTES) -> bytes:
    """Encode the v1 profile with sorted keys and no insignificant whitespace."""
    _validate(value)
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("ascii")
    if len(encoded) > max_bytes:
        raise CodecError("encoded JSON exceeds protocol byte limit")
    return encoded


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise CodecError("duplicate JSON object key")
        result[key] = value
    return result


def _not_number(_: str) -> Any:
    raise CodecError("floating point and non-finite values are forbidden")


def loads(data: bytes | str, *, max_bytes: int = MAX_BYTES) -> Any:
    """Decode untrusted JSON while rejecting duplicates and numeric ambiguity."""
    if type(data) not in (bytes, str):
        raise CodecError("JSON input must be bytes or text")
    if len(data) > max_bytes:
        raise CodecError("JSON input exceeds protocol byte limit")
    try:
        text = data.decode("utf-8", errors="strict") if type(data) is bytes else data
        if len(text.encode("utf-8", errors="strict")) > max_bytes:
            raise CodecError("JSON input exceeds protocol byte limit")
        value = json.loads(
            text, object_pairs_hook=_pairs, parse_float=_not_number,
            parse_constant=_not_number,
        )
        _validate(value)
        return value
    except (UnicodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        if isinstance(exc, CodecError):
            raise
        raise CodecError("invalid protocol JSON") from None


def digest(domain: str, value: Any) -> str:
    """Commit to a value with two domain-separated, distinct hash functions.

Both hashes must match. This does not remove hash assumptions or provide
resilience against arbitrary hash or implementation failures.
"""
    if type(domain) is not str or not 1 <= len(domain) <= 128:
        raise CodecError("invalid digest domain")
    if not domain.isascii() or any(ord(char) < 33 or ord(char) > 126 for char in domain):
        raise CodecError("invalid digest domain")
    message = b"CRYPTOGENESIS/digest/v1\x00" + domain.encode("ascii") + b"\x00" + canonical(value)
    return hashlib.sha384(message).hexdigest() + ":" + hashlib.sha3_384(message).hexdigest()
