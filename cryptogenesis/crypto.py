"""Strict multi-family signatures using OpenSSL 3.5 or newer."""

import base64
import binascii
import ctypes
import ctypes.util
import functools
import os
from pathlib import Path
import subprocess
import tempfile
from dataclasses import dataclass


@dataclass(frozen=True)
class Algorithm:
    openssl_name: str
    family: str
    public_prefix: bytes
    public_size: int
    signature_size: int


# Each fixed SubjectPublicKeyInfo header encodes the registered algorithm OID
# with absent parameters and a byte-aligned bit string of the prescribed size.
REGISTRY = {
    "ed25519": Algorithm(
        "ED25519", "elliptic-curve", bytes.fromhex("302a300506032b6570032100"), 32, 64
    ),
    "ml-dsa-44": Algorithm(
        "ML-DSA-44", "module-lattice",
        bytes.fromhex("30820532300b06096086480165030403110382052100"), 1312, 2420
    ),
    "slh-dsa-sha2-128s": Algorithm(
        "SLH-DSA-SHA2-128s", "stateless-hash",
        bytes.fromhex("3030300b0609608648016503040314032100"), 32, 7856
    ),
}
ALGORITHMS = tuple(REGISTRY)
FAMILIES = {name: profile.family for name, profile in REGISTRY.items()}
_MAX_MESSAGE_BYTES = 2 * 1024 * 1024
_MAX_PRIVATE_BYTES = 16 * 1024
_ED25519_POINT = ctypes.c_ubyte * 32
_ED25519_IDENTITY = bytes.fromhex("01" + "00" * 31)
_ED25519_ORDER_MINUS_ONE = bytes.fromhex(
    "ecd3f55c1a631258d69cf7a2def9de1400000000000000000000000000000010"
)


class CryptoError(RuntimeError):
    """OpenSSL execution or local signing failed."""


def _run(*args, data=None):
    try:
        return subprocess.run(
            ["openssl", *args],
            input=data,
            stdin=subprocess.DEVNULL if data is None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CryptoError("OpenSSL 3.5+ signature provider is unavailable") from exc


def _require(*args, data=None):
    result = _run(*args, data=data)
    if result.returncode != 0:
        raise CryptoError(f"OpenSSL {args[0]} failed")
    return result.stdout


def _encode(data):
    return base64.b64encode(data).decode("ascii")


def _decode(value, size):
    if type(value) is not str or len(value) != 4 * ((size + 2) // 3):
        return None
    try:
        raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        return None
    if len(raw) != size or _encode(raw) != value:
        return None
    return raw


def _algorithm_names(algorithms):
    if isinstance(algorithms, (bytes, str)):
        return None
    try:
        names = tuple(algorithms)
    except TypeError:
        return None
    if not all(type(name) is str and name in REGISTRY for name in names):
        return None
    if len(set(names)) != len(names):
        return None
    if len({FAMILIES[name] for name in names}) != len(names):
        return None
    return names


def _bound_payload(payload):
    return type(payload) is bytes and 0 < len(payload) <= _MAX_MESSAGE_BYTES


def _decode_public(name, value):
    profile = REGISTRY[name]
    length = len(profile.public_prefix) + profile.public_size
    raw = _decode(value, length)
    if raw is None or not raw.startswith(profile.public_prefix):
        return None
    return raw


@functools.lru_cache(maxsize=256)
def _public_check(raw):
    ed25519_prefix = REGISTRY["ed25519"].public_prefix
    if raw.startswith(ed25519_prefix) and not _valid_ed25519(raw[len(ed25519_prefix):]):
        return False
    return _run(
        "pkey", "-provider", "default", "-pubin", "-inform", "DER",
        "-pubcheck", "-noout", data=raw,
    ).returncode == 0


@functools.cache
def _sodium():
    library = os.getenv("CRYPTOGENESIS_LIBSODIUM") or ctypes.util.find_library("sodium")
    if not library:
        raise CryptoError("libsodium is required to validate Ed25519 public keys")
    try:
        sodium = ctypes.CDLL(library)
        sodium.sodium_init.argtypes = []
        sodium.sodium_init.restype = ctypes.c_int
        for name, count in (
            ("crypto_core_ed25519_is_valid_point", 1),
            ("crypto_scalarmult_ed25519_noclamp", 3),
            ("crypto_core_ed25519_add", 3),
        ):
            function = getattr(sodium, name)
            function.argtypes = [ctypes.POINTER(ctypes.c_ubyte)] * count
            function.restype = ctypes.c_int
        if sodium.sodium_init() < 0:
            raise CryptoError("libsodium initialization failed")
        return sodium
    except (OSError, AttributeError) as exc:
        raise CryptoError("libsodium with Ed25519 point validation is required") from exc


def _valid_ed25519(raw):
    sodium = _sodium()
    public = _ED25519_POINT.from_buffer_copy(raw)
    if sodium.crypto_core_ed25519_is_valid_point(public) != 1:
        return False
    # libsodium <= 1.0.20 can accept some mixed-order points in the check
    # above. Its documented subgroup check uses [L-1]P + P = identity.
    scalar = _ED25519_POINT.from_buffer_copy(_ED25519_ORDER_MINUS_ONE)
    multiple, summed = _ED25519_POINT(), _ED25519_POINT()
    if sodium.crypto_scalarmult_ed25519_noclamp(multiple, scalar, public) != 0:
        return False
    if sodium.crypto_core_ed25519_add(summed, multiple, public) != 0:
        return False
    return bytes(summed) == _ED25519_IDENTITY


def validate_public_keys(public_keys, required=ALGORITHMS):
    """Check all supplied keys and require every specified algorithm."""
    names = _algorithm_names(required)
    if type(public_keys) is not dict or not public_keys or names is None:
        return False
    if not set(names).issubset(public_keys) or _algorithm_names(public_keys) is None:
        return False
    for name, value in public_keys.items():
        raw = _decode_public(name, value)
        if raw is None or not _public_check(raw):
            return False
    return True


def generate(algorithms=ALGORITHMS):
    """Generate independent PKCS#8 private PEM keys and canonical public DER."""
    names = _algorithm_names(algorithms)
    if not names:
        raise ValueError("at least one unique registered algorithm is required")
    public_keys, private_keys = {}, {}
    for name in names:
        profile = REGISTRY[name]
        pem = _require("genpkey", "-provider", "default", "-algorithm", profile.openssl_name)
        der = _require("pkey", "-provider", "default", "-pubout", "-outform", "DER", data=pem)
        public = _encode(der)
        if _decode_public(name, public) is None or not _public_check(der):
            raise CryptoError(f"OpenSSL emitted an unexpected public key for {name}")
        public_keys[name] = public
        private_keys[name] = pem.decode("ascii")
    return public_keys, private_keys


def _write_private(path, key):
    if type(key) is not str or not 0 < len(key) <= _MAX_PRIVATE_BYTES:
        raise ValueError("invalid private key encoding")
    try:
        pem = key.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("invalid private key encoding") from exc
    if not pem.startswith(b"-----BEGIN PRIVATE KEY-----\n"):
        raise ValueError("an unencrypted PKCS#8 PEM key is required")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(pem)
    return pem


def sign(private_keys, payload_bytes, algorithms=ALGORITHMS[:2]):
    """Sign exact domain-separated bytes with the selected algorithms."""
    names = _algorithm_names(algorithms)
    if not _bound_payload(payload_bytes) or not names or type(private_keys) is not dict:
        raise ValueError("invalid signing request")
    if not set(names).issubset(private_keys):
        raise ValueError("a selected private key is unavailable")
    signatures = {}
    with tempfile.TemporaryDirectory(prefix="cg-sign-") as directory:
        message_path = Path(directory, "message")
        message_path.write_bytes(payload_bytes)
        for name in names:
            key_path = Path(directory, name)
            pem = _write_private(key_path, private_keys[name])
            der = _require("pkey", "-provider", "default", "-pubout", "-outform", "DER", data=pem)
            if _decode_public(name, _encode(der)) is None:
                raise ValueError("private key does not match its algorithm")
            sig = _require(
                "pkeyutl", "-provider", "default", "-sign", "-rawin",
                "-inkey", str(key_path), "-in", str(message_path),
            )
            if len(sig) != REGISTRY[name].signature_size:
                raise CryptoError(f"OpenSSL emitted an unexpected signature size for {name}")
            signatures[name] = _encode(sig)
    return signatures


def verify(public_keys, payload_bytes, signatures, allowed=ALGORITHMS, threshold=2):
    """Require the threshold and reject any malformed, invalid, or retired signature."""
    allowed_names = _algorithm_names(allowed)
    if not _bound_payload(payload_bytes) or not allowed_names:
        return False
    if type(threshold) is not int or not 1 <= threshold <= len(allowed_names):
        return False
    if type(public_keys) is not dict or type(signatures) is not dict:
        return False
    if not threshold <= len(signatures) <= len(allowed_names):
        return False
    names = _algorithm_names(signatures)
    if not names or not set(names).issubset(allowed_names):
        return False
    key_signatures = []
    for name in names:
        key = _decode_public(name, public_keys.get(name))
        signature = _decode(signatures[name], REGISTRY[name].signature_size)
        if key is None or signature is None or not _public_check(key):
            return False
        key_signatures.append((key, signature))

    with tempfile.TemporaryDirectory(prefix="cg-verify-") as directory:
        message_path = Path(directory, "message")
        key_path = Path(directory, "public")
        signature_path = Path(directory, "signature")
        message_path.write_bytes(payload_bytes)
        for key, signature in key_signatures:
            key_path.write_bytes(key)
            signature_path.write_bytes(signature)
            result = _run(
                "pkeyutl", "-provider", "default", "-verify", "-rawin", "-pubin",
                "-keyform", "DER", "-inkey", str(key_path),
                "-in", str(message_path), "-sigfile", str(signature_path),
            )
            if result.returncode != 0:
                return False
    return True
