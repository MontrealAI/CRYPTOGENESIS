"""Cross-check disposable recovery keys via the public Botan key generation API."""

from argparse import ArgumentParser
import base64
from contextlib import contextmanager
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
from tempfile import TemporaryDirectory

from cryptogenesis.crypto import CryptoError, KeyPair, MAX_PRIVATE_KEY_BYTES, OpenSSLCrypto
from cryptogenesis.wallet_storage import regular_fd
from ..reference import SUITES, _seeded_key, candidate_account_id, derive_inputs


PTR = C.c_void_p
OUT = C.POINTER(PTR)
CALLBACK = C.CFUNCTYPE(C.c_int, PTR, PTR, C.c_size_t)
MODES = {
    "ml-dsa-65": (b"ML-DSA", b"ML-DSA-6x5", (32,)),
    "slh-dsa-sha2-128f": (b"SLH-DSA", b"SLH-DSA-SHA2-128f", (16, 16, 16)),
}
BOTAN_VERSION = (3, 14, 1)
BOTAN_SOURCE = "01af88c039fcfaedc418b1af4d6d3a139674e591"
FIXTURES = Path(__file__).resolve().parent.parent


def _ok(result):
    if result != 0:
        raise CryptoError("Botan interoperability operation failed")


@contextmanager
def _handle(destroy):
    handle = PTR()
    try:
        yield handle
    finally:
        if handle:
            _ok(destroy(handle))


class VectorProvider:
    """Bounded, one-use seed input for each published key generation vector."""

    def __init__(self, library, expected_sha256):
        if (not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256)
                or not library.is_absolute()):
            raise CryptoError("select a regular Botan library by absolute path and its authenticated SHA-256")
        # The loader consumes the same private snapshot that was hashed.
        with TemporaryDirectory(prefix="sovereign-botan-") as temporary:
            snapshot = Path(temporary) / library.name
            with os.fdopen(regular_fd(library), "rb") as source, snapshot.open("x+b") as verified:
                if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                    raise CryptoError("select a regular Botan library by absolute path and its authenticated SHA-256")
                shutil.copyfileobj(source, verified)
                verified.flush()
                verified.seek(0)
                if hashlib.file_digest(verified, "sha256").hexdigest() != expected_sha256:
                    raise CryptoError("Botan library does not match its authenticated SHA-256")
            self.lib = C.CDLL(str(snapshot))
        for name, restype, argtypes in (
            ("rng_init_custom", C.c_int, (OUT, C.c_char_p, PTR, CALLBACK, PTR, PTR)),
            ("rng_destroy", C.c_int, (PTR,)),
            ("privkey_create", C.c_int, (OUT, C.c_char_p, C.c_char_p, PTR)),
            ("privkey_destroy", C.c_int, (PTR,)),
            ("privkey_view_pem", C.c_int, (PTR, PTR, CALLBACK)),
            ("privkey_export_pubkey", C.c_int, (OUT, PTR)),
            ("pubkey_destroy", C.c_int, (PTR,)),
            ("pubkey_view_der", C.c_int, (PTR, PTR, CALLBACK)),
            ("version_major", C.c_uint32, ()),
            ("version_minor", C.c_uint32, ()),
            ("version_patch", C.c_uint32, ()),
        ):
            call = getattr(self.lib, f"botan_{name}")
            call.restype, call.argtypes = restype, argtypes
        version = (
            self.lib.botan_version_major(),
            self.lib.botan_version_minor(),
            self.lib.botan_version_patch(),
        )
        if version != BOTAN_VERSION:
            raise CryptoError("the Botan version differs from the qualification pin")

    @staticmethod
    def _view(export, key):
        result = None

        @CALLBACK
        def copy(_, address, length):
            nonlocal result
            if result is not None or not address or not 1 <= length <= MAX_PRIVATE_KEY_BYTES:
                return -1
            result = C.string_at(address, length)
            return 0

        _ok(export(key, None, copy))
        if result is None:
            raise CryptoError("Botan returned no encoded key")
        return result

    def key(self, algorithm, seed):
        if algorithm not in MODES or type(seed) is not bytes or len(seed) != SUITES[algorithm]:
            raise CryptoError("invalid public-vector seed length or suite")
        name, mode, draw_sizes = MODES[algorithm]
        lib = self.lib
        buffer = C.create_string_buffer(seed)
        offset = 0
        sizes = iter(draw_sizes)
        invalid_draw = False

        @CALLBACK
        def read(_, address, length):
            nonlocal offset, invalid_draw
            if invalid_draw or not address or length != next(sizes, -1):
                invalid_draw = True
                return -1
            C.memmove(address, C.addressof(buffer) + offset, length)
            offset += length
            return 0

        try:
            with _handle(lib.botan_rng_destroy) as rng, _handle(lib.botan_privkey_destroy) as private:
                _ok(lib.botan_rng_init_custom(C.byref(rng), b"recovery-vector", None, read, None, None))
                _ok(lib.botan_privkey_create(C.byref(private), name, mode, rng))
                if invalid_draw or offset != len(seed):
                    raise CryptoError("Botan changed the expected seed consumption")
                with _handle(lib.botan_pubkey_destroy) as public:
                    _ok(lib.botan_privkey_export_pubkey(C.byref(public), private))
                    der = self._view(lib.botan_pubkey_view_der, public)
                pem = self._view(lib.botan_privkey_view_pem, private).removesuffix(b"\0")
                return KeyPair(algorithm, pem, base64.b64encode(der).decode("ascii"))
        finally:
            C.memset(buffer, 0, len(buffer))


def _compare(crypto, provider, suite, seed):
    candidate = provider.key(suite, seed)
    reference = _seeded_key(crypto, suite, seed)
    if candidate.public_key != reference.public_key or not crypto.validate_public_key(suite, candidate.public_key):
        raise CryptoError("Botan and the native wallet disagree on the encoded public key")
    message = b"SOVEREIGN/qualification/recovery-provider/v1"
    signature = crypto.sign(candidate, message)
    if (not crypto.verify(suite, reference.public_key, signature, message)
            or crypto.verify(suite, reference.public_key, signature, message + b"!")):
        raise CryptoError("OpenSSL did not produce a compatible native signature")
    return candidate


def qualify(botan_library, openssl_library, expected_sha256):
    provider = VectorProvider(botan_library, expected_sha256)
    crypto = OpenSSLCrypto(memory_library=openssl_library)
    fixture = json.loads((FIXTURES / "acvp-keygen.json").read_text(encoding="utf-8"))
    counts = {}
    for group in fixture["groups"]:
        suite = group["suite"]
        for case in group["cases"]:
            key = _compare(crypto, provider, suite, bytes.fromhex(case["seed"]))
            raw = base64.b64decode(key.public_key, validate=True)[-group["public_bytes"]:]
            if hashlib.sha256(raw).hexdigest() != case["public_sha256"]:
                raise CryptoError(f"{suite} public key differs from NIST vector {case['case']}")
        counts[suite] = len(group["cases"])
    if counts != {"ml-dsa-65": 25, "slh-dsa-sha2-128f": 10}:
        raise CryptoError("qualification requires all enrolled NIST vectors")

    vector = json.loads((FIXTURES / "bip39-vectors.json").read_text(encoding="utf-8"))[0]
    phrase = vector["mnemonic"]
    chain = "0" * 96 + ":" + "1" * 96
    identities = set()
    for selected_chain, secret, index in (
        (chain, "", 0),
        (chain, "TREZOR", 0),
        (chain, "TREZOR", 1),
        ("2" * 96 + ":" + "1" * 96, "TREZOR", 0),
    ):
        seeds = derive_inputs(phrase, secret, selected_chain, index)
        keys = {suite: _compare(crypto, provider, suite, seed) for suite, seed in seeds.items()}
        identities.add(candidate_account_id(selected_chain, keys))
    if len(identities) != 4:
        raise CryptoError("derived public identities did not distinguish the four recovery inputs")
    return {
        "scope": "public-vectors-only",
        "botan": ".".join(map(str, BOTAN_VERSION)),
        "botan_source": BOTAN_SOURCE,
        "botan_library_sha256": expected_sha256,
        "openssl": crypto.memory.version,
        "nist_key_generation_vectors": counts,
        "mnemonic_contexts": len(identities),
        "native_signature_roundtrips": sum(counts.values()) + len(identities) * len(SUITES),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--botan", type=Path, required=True)
    parser.add_argument("--botan-sha256", required=True)
    parser.add_argument("--libcrypto", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(qualify(args.botan, args.libcrypto, args.botan_sha256), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
