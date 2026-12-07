"""Bounded, real signature operations through OpenSSL 3.5 or newer.

No signature algorithm is implemented here. Keys use canonical base64 DER
SubjectPublicKeyInfo, with strict encoding and libsodium Ed25519 point checks.
Private keys never occur in subprocess arguments.
This subprocess adapter is a research implementation, not an HSM integration.
"""

from __future__ import annotations

import base64
import binascii
import ctypes
import ctypes.util
from dataclasses import dataclass, field
from functools import lru_cache
import hmac
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from types import MappingProxyType


class CryptoError(ValueError):
    """A cryptographic operation cannot safely be completed."""


@dataclass(frozen=True)
class Algorithm:
    name: str
    openssl_name: str
    family: str
    oid: str
    public_bytes: int
    signature_bytes: int


ALGORITHMS = MappingProxyType({
    "ed25519": Algorithm(
        "ed25519", "ED25519", "elliptic-curve", "1.3.101.112", 32, 64
    ),
    "ml-dsa-65": Algorithm(
        "ml-dsa-65", "ML-DSA-65", "lattice", "2.16.840.1.101.3.4.3.18",
        1952, 3309,
    ),
    "slh-dsa-sha2-128f": Algorithm(
        "slh-dsa-sha2-128f", "SLH-DSA-SHA2-128f", "hash-based",
        "2.16.840.1.101.3.4.3.21", 32, 17088,
    ),
})
DEFAULT_ALGORITHMS = tuple(ALGORITHMS)
RESERVE_ALGORITHMS = MappingProxyType({
    "rsa-pss-3072-sha384": Algorithm(
        "rsa-pss-3072-sha384", "RSA-PSS", "integer-factorization", "1.2.840.113549.1.1.10",
        398, 384,
    ),
})
SUPPORTED_ALGORITHMS = MappingProxyType({**ALGORITHMS, **RESERVE_ALGORITHMS})
MAX_PUBLIC_KEY_BYTES = 4096
MAX_PRIVATE_KEY_BYTES = 32768
MAX_MESSAGE_BYTES = 4 * 1024 * 1024
OPERATION_TIMEOUT_SECONDS = 20
SIGNATURE_CONTEXT = "CRYPTOGENESIS-v1"
_ED25519_POINT = ctypes.c_ubyte * 32
_ED25519_IDENTITY = b"\x01" + bytes(31)
_ED25519_ORDER_MINUS_ONE = bytes.fromhex(
    "ecd3f55c1a631258d69cf7a2def9de1400000000000000000000000000000010"
)
# One canonical RFC 4055 AlgorithmIdentifier parameter profile. The digest
# AlgorithmIdentifiers include NULL as emitted by OpenSSL. The trailer field
# uses its DER default (1) and therefore is omitted. The key restricts the
# minimum salt length. Each sign/verify operation sets the exact length.
_RSA_PSS_PARAMETERS = bytes.fromhex(
    "30 34"
    " a0 0f 30 0d 06 09 60 86 48 01 65 03 04 02 02 05 00"
    " a1 1c 30 1a 06 09 2a 86 48 86 f7 0d 01 01 08"
    " 30 0d 06 09 60 86 48 01 65 03 04 02 02 05 00"
    " a2 03 02 01 30"
)


@dataclass(frozen=True)
class KeyPair:
    algorithm: str
    private_pem: bytes = field(repr=False)
    public_key: str = field(repr=False)


def _algorithm(name: str) -> Algorithm:
    if type(name) is not str or name not in SUPPORTED_ALGORITHMS:
        raise CryptoError("Unsupported signature algorithm")
    return SUPPORTED_ALGORITHMS[name]


def _decode_base64(value: str, maximum: int) -> bytes:
    if type(value) is not str or not value or len(value) > 4 * ((maximum + 2) // 3):
        raise CryptoError("Invalid encoded cryptographic material")
    try:
        decoded = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise CryptoError("Invalid encoded cryptographic material") from exc
    if len(decoded) > maximum or base64.b64encode(decoded).decode("ascii") != value:
        raise CryptoError("Noncanonical encoded cryptographic material")
    return decoded


def _oid_bytes(oid: str) -> bytes:
    arcs = [int(value) for value in oid.split(".")]
    encoded = bytearray()
    for value in [40 * arcs[0] + arcs[1], *arcs[2:]]:
        octets = [value & 0x7F]
        value >>= 7
        while value:
            octets.append(0x80 | (value & 0x7F))
            value >>= 7
        encoded.extend(reversed(octets))
    return bytes(encoded)


def _tlv(data: bytes, offset: int, tag: int) -> tuple[bytes, int]:
    """Read one minimal DER TLV; indefinite and nonminimal lengths fail."""
    if offset + 2 > len(data) or data[offset] != tag:
        raise CryptoError("Invalid public-key encoding")
    first = data[offset + 1]
    offset += 2
    if first < 128:
        length = first
    else:
        count = first & 0x7F
        if count == 0 or count > 4 or offset + count > len(data):
            raise CryptoError("Invalid public-key encoding")
        if data[offset] == 0:
            raise CryptoError("Nonminimal public-key encoding")
        length = int.from_bytes(data[offset:offset + count], "big")
        offset += count
        if length < 128:
            raise CryptoError("Nonminimal public-key encoding")
    end = offset + length
    if end > len(data):
        raise CryptoError("Truncated public-key encoding")
    return data[offset:end], end


def _validate_spki(algorithm: Algorithm, data: bytes) -> None:
    outer, end = _tlv(data, 0, 0x30)
    if end != len(data):
        raise CryptoError("Trailing public-key data")
    identifier, cursor = _tlv(outer, 0, 0x30)
    oid, oid_end = _tlv(identifier, 0, 0x06)
    expected_parameters = _RSA_PSS_PARAMETERS if algorithm.openssl_name == "RSA-PSS" else b""
    if identifier[oid_end:] != expected_parameters or oid != _oid_bytes(algorithm.oid):
        raise CryptoError("Public key does not match its algorithm")
    bits, bits_end = _tlv(outer, cursor, 0x03)
    if bits_end != len(outer) or len(bits) != algorithm.public_bytes + 1 or bits[0] != 0:
        raise CryptoError("Invalid public-key bit string")
    if algorithm.name == "ed25519" and not _valid_ed25519_point(bits[1:]):
        raise CryptoError("Invalid Ed25519 public point")
    if algorithm.openssl_name == "RSA-PSS":
        _validate_rsa_public_key(bits[1:])


def _validate_rsa_public_key(data: bytes) -> None:
    """Require the unique positive DER form, exact size and fixed exponent."""
    sequence, end = _tlv(data, 0, 0x30)
    modulus, offset = _tlv(sequence, 0, 0x02)
    exponent, exponent_end = _tlv(sequence, offset, 0x02)
    if end != len(data) or exponent_end != len(sequence) or exponent != b"\x01\x00\x01":
        raise CryptoError("Invalid RSA public exponent or trailing data")
    # A 3072-bit, positive modulus always needs exactly one sign octet.
    if len(modulus) != 385 or modulus[0] != 0 or modulus[1] < 0x80 or modulus[-1] % 2 == 0:
        raise CryptoError("Invalid RSA public modulus")


@lru_cache(maxsize=1)
def _sodium() -> ctypes.CDLL:
    library = os.environ.get("CRYPTOGENESIS_LIBSODIUM") or ctypes.util.find_library("sodium")
    if not library:
        raise CryptoError("libsodium is required for Ed25519 public-key validation")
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


def _valid_ed25519_point(raw: bytes) -> bool:
    sodium = _sodium()
    public = _ED25519_POINT.from_buffer_copy(raw)
    if sodium.crypto_core_ed25519_is_valid_point(public) != 1:
        return False
    # libsodium <= 1.0.20 may accept mixed-order points in the check above.
    # Its compatibility check tests [L-1]P + P = identity:
    # https://doc.libsodium.org/advanced/point-arithmetic
    scalar = _ED25519_POINT.from_buffer_copy(_ED25519_ORDER_MINUS_ONE)
    multiple, summed = _ED25519_POINT(), _ED25519_POINT()
    if sodium.crypto_scalarmult_ed25519_noclamp(multiple, scalar, public) != 0:
        return False
    if sodium.crypto_core_ed25519_add(summed, multiple, public) != 0:
        return False
    return bytes(summed) == _ED25519_IDENTITY


def _message(message: bytes) -> None:
    # pkeyutl does not support an empty input file. Protocol transcripts always
    # contain a domain tag; reject empty input explicitly rather than silently
    # changing the message or returning an implementation-dependent error.
    if type(message) is not bytes or not (1 <= len(message) <= MAX_MESSAGE_BYTES):
        raise CryptoError("Message must be nonempty bytes within the protocol size limit")


class OpenSSLCrypto:
    """Allowlisted signature backend with finite process and input bounds.

    Verification failures, malformed material, and unavailable verification
    operations return False.  Key generation and signing failures raise
    CryptoError. Messages must be nonempty, domain-separated transcripts.
    Unlocked private-key PEM bytes pass through process memory and standard
    input. Only public transcripts are written to temporary files.
    """

    def __init__(self, binary: str | None = None, *, memory_library=None):
        if binary is not None and (type(binary) is not str or not binary):
            raise CryptoError("Invalid OpenSSL executable")
        self.memory = None
        self._signer = None
        if binary is None and memory_library is None:
            variable = "CRYPTOGENESIS_LIBCRYPTO" if os.name == "nt" else "CRYPTOGENESIS_BUNDLED_LIBCRYPTO"
            memory_library = os.environ.get(variable)
        if os.name == "nt" or memory_library is not None:
            from ._evp import MemoryCrypto

            if not memory_library or binary is not None:
                raise CryptoError("the memory backend requires its selected libcrypto")
            self.memory = self._signer = MemoryCrypto(memory_library)
            self.version = self.memory.version
            _sodium()
            return
        resolved = shutil.which(binary or "openssl")
        if not resolved:
            raise CryptoError("OpenSSL 3.5 or newer is required")
        self.binary = str(Path(resolved).resolve())
        # Ignore external OpenSSL configuration/provider overrides.  The
        # selected executable and its installed default provider are trusted.
        self._environment = dict(os.environ)
        for name in ("OPENSSL_CONF_INCLUDE", "OPENSSL_ENGINES", "OPENSSL_MODULES"):
            self._environment.pop(name, None)
        self._environment.update({"OPENSSL_CONF": os.devnull, "LC_ALL": "C", "LANG": "C"})
        result = self._run(["version"])
        self.version = result.stdout.decode("ascii", errors="replace").strip()
        match = re.match(r"OpenSSL (\d+)\.(\d+)\.(\d+)(?:\D|$)", self.version)
        if not match or tuple(map(int, match.groups())) < (3, 5, 0):
            raise CryptoError("OpenSSL 3.5 or newer is required")
        available = self._run(["list", "-signature-algorithms", "-provider", "default"])
        names = available.stdout.decode("ascii", errors="replace").upper()
        if any(item.openssl_name.upper() not in names for item in ALGORITHMS.values()):
            raise CryptoError("Required signature algorithms are unavailable in OpenSSL")
        _sodium()
        if sys.platform == "darwin":
            # pkeyutl requires a key filename. Homebrew ships libcrypto next to the selected CLI.
            # Sign with its default provider in memory, without reopening the private input as a file.
            from ._evp import MemoryCrypto
            library = Path(self.binary).parent.parent / "lib/libcrypto.3.dylib"
            if binary is None or library.is_file():
                self._signer = MemoryCrypto(library)
                runtime = self.version.partition(" (Library: ")[2].removesuffix(")") or self.version
                if self._signer.version != runtime:
                    raise CryptoError("selected libcrypto differs from the OpenSSL executable's runtime")

    def _run(self, arguments: list[str], *, reject_failure: bool = True,
             input_bytes: bytes | None = None) -> subprocess.CompletedProcess:
        try:
            result = subprocess.run(
                [self.binary, *arguments], stdin=subprocess.DEVNULL if input_bytes is None else None, input=input_bytes,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
                timeout=OPERATION_TIMEOUT_SECONDS, env=self._environment,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CryptoError("OpenSSL operation unavailable or timed out") from exc
        if reject_failure and result.returncode != 0:
            # Never propagate stderr: it can include paths, input values, or
            # key diagnostics.  No PEM, passphrase, or message goes in argv.
            raise CryptoError("OpenSSL operation failed")
        return result

    @staticmethod
    def _provider_options() -> list[str]:
        return ["-provider", "default", "-propquery", "provider=default"]

    @staticmethod
    def _signature_options(algorithm: Algorithm) -> list[str]:
        if algorithm.name == "ed25519":
            return []
        if algorithm.openssl_name == "RSA-PSS":
            return [
                "-digest", "sha384", "-pkeyopt", "rsa_padding_mode:pss",
                "-pkeyopt", "rsa_pss_saltlen:48", "-pkeyopt", "rsa_mgf1_md:sha384",
            ]
        return ["-pkeyopt", f"context-string:{SIGNATURE_CONTEXT}"]

    @staticmethod
    def _keygen_options(algorithm: Algorithm) -> list[str]:
        if algorithm.openssl_name != "RSA-PSS":
            return []
        return [
            "-pkeyopt", "rsa_keygen_bits:3072", "-pkeyopt", "rsa_keygen_pubexp:65537",
            "-pkeyopt", "rsa_pss_keygen_md:sha384", "-pkeyopt", "rsa_pss_keygen_mgf1_md:sha384",
            "-pkeyopt", "rsa_pss_keygen_saltlen:48",
        ]

    @staticmethod
    def _memory_controls(arguments):
        return [tuple(option.split(":", 1)) for flag, option in zip(arguments[::2], arguments[1::2], strict=True)
                if flag == "-pkeyopt"]

    def _memory_signature(self, algorithm, material, message, signature=None):
        digest = b"SHA384" if algorithm.openssl_name == "RSA-PSS" else None
        return self._signer.signature(material, message, length=algorithm.signature_bytes,
            options=self._memory_controls(self._signature_options(algorithm)), digest=digest, signature=signature)

    @lru_cache(maxsize=256)
    def _validated_public_bytes(self, name: str, public_key: str) -> bytes:
        # Cache successful validation only. In particular, a transient process
        # timeout must not make a valid owner's key permanently unavailable.
        algorithm = _algorithm(name)
        raw = _decode_base64(public_key, MAX_PUBLIC_KEY_BYTES)
        _validate_spki(algorithm, raw)
        if self.memory is not None:
            self.memory.check_public(raw)
            return raw
        with tempfile.TemporaryDirectory(prefix="cryptogenesis-public-") as directory:
            path = Path(directory) / "public.der"
            path.write_bytes(raw)
            self._run([
                "pkey", "-pubin", "-inform", "DER", "-in", str(path),
                "-pubcheck", "-noout", *self._provider_options(),
            ])
        return raw

    def _public_bytes(self, name: str, public_key: str) -> bytes | None:
        # Guard before the cache so unhashable values and oversized strings
        # cannot produce cache errors or retain arbitrary amounts of memory.
        if type(name) is not str or name not in SUPPORTED_ALGORITHMS or type(public_key) is not str:
            return None
        if len(public_key) > 4 * ((MAX_PUBLIC_KEY_BYTES + 2) // 3):
            return None
        try:
            return self._validated_public_bytes(name, public_key)
        except (CryptoError, OSError):
            return None

    def validate_public_key(self, algorithm: str, public_key: str) -> bool:
        return self._public_bytes(algorithm, public_key) is not None

    def generate(self, algorithm: str) -> KeyPair:
        selected = _algorithm(algorithm)
        controls = self._keygen_options(selected)
        if self.memory is not None:
            pem = self.memory.generate(selected.openssl_name, self._memory_controls(controls))
        else:
            pem = self._run(["genpkey", "-algorithm", selected.openssl_name,
                             *controls, *self._provider_options()]).stdout
        if not 1 <= len(pem) <= MAX_PRIVATE_KEY_BYTES:
            raise CryptoError("Unexpected private-key size")
        public = base64.b64encode(self._private_public_bytes(pem)).decode("ascii")
        if not self.validate_public_key(algorithm, public):
            raise CryptoError("Generated public key failed validation")
        return KeyPair(algorithm, pem, public)

    def _private_public_bytes(self, pem):
        if self.memory is not None:
            return self.memory.public_bytes(pem)
        return self._run(["pkey", "-passin", "pass:", "-pubout",
                          "-outform", "DER", *self._provider_options()], input_bytes=pem).stdout

    def sign(self, key: KeyPair, message: bytes) -> str:
        _message(message)
        if not isinstance(key, KeyPair):
            raise CryptoError("Signing requires a KeyPair")
        selected = _algorithm(key.algorithm)
        public = self._public_bytes(key.algorithm, key.public_key)
        if public is None:
            raise CryptoError("Invalid signing public key")
        if type(key.private_pem) is not bytes or not (1 <= len(key.private_pem) <= MAX_PRIVATE_KEY_BYTES):
            raise CryptoError("Invalid private-key material")
        if not hmac.compare_digest(self._private_public_bytes(key.private_pem), public):
            raise CryptoError("Private key does not match its public key")
        if self._signer is not None:
            return base64.b64encode(self._memory_signature(selected, key.private_pem, message)).decode("ascii")
        try:
            with tempfile.TemporaryDirectory(prefix="cryptogenesis-sign-") as directory:
                payload = Path(directory) / "message.bin"
                payload.write_bytes(message)
                signature = self._run([
                    "pkeyutl", "-sign", "-rawin", "-inkey", "/dev/stdin", "-passin", "pass:", "-in", str(payload),
                    *self._signature_options(selected), *self._provider_options(),
                ], input_bytes=key.private_pem).stdout
                if len(signature) != selected.signature_bytes:
                    raise CryptoError("Unexpected signature size")
                return base64.b64encode(signature).decode("ascii")
        except OSError as exc:
            raise CryptoError("Cannot create temporary cryptographic material") from exc

    def verify(self, algorithm: str, public_key: str, signature: str, message: bytes) -> bool:
        try:
            _message(message)
            selected = _algorithm(algorithm)
            public = self._public_bytes(algorithm, public_key)
            if public is None:
                return False
            signed = _decode_base64(signature, selected.signature_bytes)
            if len(signed) != selected.signature_bytes:
                return False
            if self.memory is not None:
                return self._memory_signature(selected, public, message, signature=signed)
            with tempfile.TemporaryDirectory(prefix="cryptogenesis-verify-") as directory:
                path = Path(directory)
                (path / "public.der").write_bytes(public)
                (path / "message.bin").write_bytes(message)
                (path / "signature.bin").write_bytes(signed)
                result = self._run([
                    "pkeyutl", "-verify", "-rawin", "-pubin", "-keyform", "DER",
                    "-inkey", str(path / "public.der"), "-in", str(path / "message.bin"),
                    "-sigfile", str(path / "signature.bin"),
                    *self._signature_options(selected), *self._provider_options(),
                ], reject_failure=False)
            return result.returncode == 0
        except (CryptoError, OSError):
            return False

    def doctor(self) -> dict:
        """Run ephemeral key generation, signing, and verification for each suite."""
        results = []
        for name, algorithm in ALGORITHMS.items():
            try:
                pair = self.generate(name)
                message = b"CRYPTOGENESIS/v1/backend-self-test"
                signature = self.sign(pair, message)
                valid = self.verify(name, pair.public_key, signature, message)
                altered_rejected = not self.verify(name, pair.public_key, signature, message + b"!")
                results.append({
                    "algorithm": name, "family": algorithm.family,
                    "public_key_bytes": len(base64.b64decode(pair.public_key)),
                    "signature_bytes": algorithm.signature_bytes,
                    "ok": valid and altered_rejected,
                })
            except CryptoError:
                results.append({"algorithm": name, "family": algorithm.family, "ok": False})
        return {"ok": all(item["ok"] for item in results), "openssl": self.version, "algorithms": results}
