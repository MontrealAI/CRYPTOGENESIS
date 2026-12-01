"""Ristretto255 operations for the lab's additive commitments."""

import ctypes
from functools import cache
from hashlib import sha512
from secrets import randbelow

from cryptogenesis.crypto import _sodium

ORDER = 2**252 + 27742317777372353535851937790883648493
IDENTITY = bytes(32)


@cache
def _function(name, arity):
    function = getattr(_sodium(), name)
    function.argtypes = [ctypes.c_char_p] * arity
    function.restype = ctypes.c_int
    return function


def _point(name, *values):
    out = ctypes.create_string_buffer(32)
    if _function(name, len(values) + 1)(out, *values) != 0:
        raise ValueError("Ristretto255 operation failed")
    return out.raw


def hex_bytes(value, length=32):
    if (type(value) is not str or len(value) != 2 * length
            or any(char not in "0123456789abcdef" for char in value)):
        raise ValueError("expected a canonical hexadecimal value")
    return bytes.fromhex(value)


def point(value):
    raw = hex_bytes(value)
    if _function("crypto_core_ristretto255_is_valid_point", 1)(raw) != 1:
        raise ValueError("invalid Ristretto255 point encoding")
    return raw


def scalar(value):
    result = int.from_bytes(hex_bytes(value), "little")
    if result >= ORDER:
        raise ValueError("noncanonical Ristretto255 scalar")
    return result


def encode_scalar(value):
    return value.to_bytes(32, "little")


def blind():
    return randbelow(ORDER)


@cache
def _blinding_generator():
    seed = sha512(b"CRYPTOGENESIS/AUTOGENESIS/observation/blinding-generator/v1").digest()
    generator = _point("crypto_core_ristretto255_from_hash", seed)
    if generator in {IDENTITY, _point("crypto_scalarmult_ristretto255_base", encode_scalar(1))}:
        raise ValueError("invalid blinding generator")
    return generator


def add(left, right):
    return _point("crypto_core_ristretto255_add", left, right)


def sub(left, right):
    return _point("crypto_core_ristretto255_sub", left, right)


def commit(value, blinding):
    value %= ORDER
    clear = _point("crypto_scalarmult_ristretto255_base", encode_scalar(value)) if value else IDENTITY
    hidden = (_point("crypto_scalarmult_ristretto255", encode_scalar(blinding), _blinding_generator())
              if blinding else IDENTITY)
    return add(clear, hidden)
