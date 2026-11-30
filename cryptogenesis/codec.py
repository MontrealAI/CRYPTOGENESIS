"""Canonical UTF-8 encoding for the GENESIS v1 protocol."""

import hashlib
import json
import re


MAX_SAFE_INTEGER = (1 << 53) - 1
_DOMAIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")


def _integer(text):
    if len(text) > 17 or text == "-0":
        raise ValueError("noncanonical or out-of-range integer")
    value = int(text)
    if not -MAX_SAFE_INTEGER <= value <= MAX_SAFE_INTEGER:
        raise ValueError("integer outside interoperable range")
    return value


def _reject_number(_text):
    raise ValueError("only signed safe integers are supported")


def _unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate object key")
        result[key] = value
    return result


def _validate(value):
    kind = type(value)
    if value is None or kind is bool:
        return
    if kind is int:
        if not -MAX_SAFE_INTEGER <= value <= MAX_SAFE_INTEGER:
            raise ValueError("integer outside interoperable range")
        return
    if kind is str:
        value.encode("utf-8", "strict")
        return
    if kind is list:
        for child in value:
            _validate(child)
        return
    if kind is dict:
        for key, child in value.items():
            if type(key) is not str:
                raise ValueError("object keys must be strings")
            key.encode("utf-8", "strict")
            _validate(child)
        return
    raise ValueError("value must be a JSON object, array, string, safe integer, boolean, or null")


def canonical(obj):
    """Encode GENESIS JSON using code-point key order and no whitespace."""
    try:
        _validate(obj)
        return json.dumps(
            obj,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("invalid Unicode or JSON nesting") from exc


def loads(raw):
    """Decode JSON without duplicate keys, floats, or ambiguous integers."""
    try:
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "strict")
        if not isinstance(raw, str):
            raise ValueError("JSON input must be UTF-8 bytes or text")
        obj = json.loads(
            raw,
            object_pairs_hook=_unique_object,
            parse_int=_integer,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
        _validate(obj)
        return obj
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("invalid UTF-8 or JSON nesting") from exc


def digest(obj):
    """Return the hexadecimal SHA-256 digest of canonical JSON."""
    return hashlib.sha256(canonical(obj)).hexdigest()


def message(domain, payload):
    """Bind canonical payload bytes to a specific protocol signing domain."""
    if not isinstance(domain, str) or not _DOMAIN.fullmatch(domain):
        raise ValueError("invalid signing domain")
    return b"CRYPTOGENESIS\0v1\0" + domain.encode("ascii") + b"\0" + canonical(payload)
