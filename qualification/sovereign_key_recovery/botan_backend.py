"""Pinned Botan derivation for interoperability testing with disposable TEST keys."""

import base64
import ctypes as C
from hashlib import file_digest
from pathlib import Path
import re

from cryptogenesis.crypto import CryptoError, KeyPair, MAX_PRIVATE_KEY_BYTES

from .reference import SUITES


SOURCE = "01af88c039fcfaedc418b1af4d6d3a139674e591"
VERSION = (3, 14, 1)
MODES = {
    "ml-dsa-65": (b"ML-DSA", b"ML-DSA-6x5"),
    "slh-dsa-sha2-128f": (b"SLH-DSA", b"SLH-DSA-SHA2-128f"),
}
PTR = C.c_void_p
CALLBACK = C.CFUNCTYPE(C.c_int, PTR, PTR, C.c_size_t)


class BotanRecovery:
    def __init__(self, library: Path, expected_hash: str):
        if not re.fullmatch(r"[0-9a-f]{64}", expected_hash) or not library.is_absolute() or library.is_symlink():
            raise CryptoError("provide an absolute Botan library path and its authenticated SHA-256")
        with library.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != expected_hash:
                raise CryptoError("Botan qualification library digest does not match")
        self.lib = C.CDLL(str(library))
        for name, types in (
            ("botan_rng_init_custom", (C.POINTER(PTR), C.c_char_p, PTR, CALLBACK, PTR, PTR)),
            ("botan_rng_destroy", (PTR,)),
            ("botan_privkey_create", (C.POINTER(PTR), C.c_char_p, C.c_char_p, PTR)),
            ("botan_privkey_view_pem", (PTR, PTR, CALLBACK)),
            ("botan_privkey_destroy", (PTR,)),
        ):
            function = getattr(self.lib, name)
            function.argtypes, function.restype = types, C.c_int
        version = []
        for part in ("major", "minor", "patch"):
            function = getattr(self.lib, f"botan_version_{part}")
            function.argtypes, function.restype = (), C.c_uint32
            version.append(function())
        if tuple(version) != VERSION:
            raise CryptoError("Botan version differs from the enrolled qualification release")

    def key(self, crypto, suite, seed):
        if suite not in MODES or type(seed) is not bytes or len(seed) != SUITES[suite] or crypto.memory is None:
            raise CryptoError("invalid Botan qualification seed or OpenSSL provider")
        cursor = 0
        seed_buffer = C.create_string_buffer(seed, len(seed))
        private = None

        @CALLBACK
        def supply(_context, out, length):
            nonlocal cursor
            if not out or not 0 < length <= len(seed) - cursor:
                return -1
            C.memmove(out, C.byref(seed_buffer, cursor), length)
            cursor += length
            return 0

        @CALLBACK
        def capture(_context, source, length):
            nonlocal private
            if private is not None or not source or not 1 <= length <= MAX_PRIVATE_KEY_BYTES:
                return -1
            private = C.string_at(source, length).removesuffix(b"\0")
            return 0

        rng, key = PTR(), PTR()
        try:
            if self.lib.botan_rng_init_custom(C.byref(rng), b"SOVEREIGN TEST key input", None, supply, None, None):
                raise CryptoError("could not initialize the Botan qualification key input")
            if self.lib.botan_privkey_create(C.byref(key), *MODES[suite], rng) or cursor != len(seed):
                raise CryptoError("Botan did not consume the exact qualification key input")
            if self.lib.botan_privkey_view_pem(key, None, capture) or not private:
                raise CryptoError("Botan did not export a valid qualification private key")
            public = base64.b64encode(crypto.memory.public_bytes(private)).decode("ascii")
            if not crypto.validate_public_key(suite, public):
                raise CryptoError("OpenSSL did not accept the Botan qualification key")
            return KeyPair(suite, private, public)
        finally:
            C.memset(seed_buffer, 0, len(seed_buffer))
            if key:
                self.lib.botan_privkey_destroy(key)
            if rng:
                self.lib.botan_rng_destroy(rng)
