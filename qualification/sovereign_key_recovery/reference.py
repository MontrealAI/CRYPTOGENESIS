"""Research-only, 24-word BIP-39 recovery and versioned native seed derivation.

Never use this candidate with actual assets or an existing recovery secret.
No network, browser, CLI argument, secret file, or production enrollment path.
"""
from __future__ import annotations

import base64
import ctypes as C
import hashlib
import hmac
from pathlib import Path
import re
import secrets
import unicodedata

PROFILE = "sovereign-key-one-recovery-v1-candidate"
SALT = b"MONTREAL.AI/SOVEREIGN-KEY-ONE/recovery/v1"
SUITES = {"ml-dsa-65": 32, "slh-dsa-sha2-128f": 48}
WORDS = tuple(Path(__file__).with_name("english.txt").read_text(encoding="ascii").splitlines())
if len(WORDS) != 2048 or tuple(sorted(set(WORDS))) != WORDS:
    raise RuntimeError("invalid BIP-39 English wordlist")
INDEX = {word: index for index, word in enumerate(WORDS)}


def encode_entropy(entropy: bytes) -> str:
    if type(entropy) is not bytes or len(entropy) != 32:
        raise ValueError("the 24-word profile requires exactly 32 entropy bytes")
    value = (int.from_bytes(entropy, "big") << 8) | hashlib.sha256(entropy).digest()[0]
    return " ".join(WORDS[(value >> shift) & 2047] for shift in range(253, -1, -11))


def generate_mnemonic() -> str:
    return encode_entropy(secrets.token_bytes(32))


def decode_mnemonic(phrase: str) -> bytes:
    if type(phrase) is not str or len(phrase) > 1024:
        raise ValueError("invalid 24-word recovery phrase")
    words = unicodedata.normalize("NFKD", phrase).split()
    if len(words) != 24:
        raise ValueError("expected exactly 24 recovery words")
    value = 0
    for word in words:
        if word not in INDEX:
            raise ValueError("invalid recovery word")
        value = (value << 11) | INDEX[word]
    entropy = (value >> 8).to_bytes(32, "big")
    if value & 255 != hashlib.sha256(entropy).digest()[0]:
        raise ValueError("invalid recovery checksum")
    return entropy


def bip39_seed(phrase: str, additional_secret: str = "") -> bytes:
    entropy = decode_mnemonic(phrase)
    if type(additional_secret) is not str or len(additional_secret) > 4096:
        raise ValueError("invalid additional secret")
    # Match BIP-39 exactly; no trimming or case-folding of the optional secret.
    try:
        salt = ("mnemonic" + unicodedata.normalize("NFKD", additional_secret)).encode("utf-8")
    except UnicodeError:
        raise ValueError("invalid additional secret encoding") from None
    if len(salt) > 4096:
        raise ValueError("additional secret exceeds the supported encoded length")
    return hashlib.pbkdf2_hmac("sha512", encode_entropy(entropy).encode("ascii"), salt, 2048, 64)


def derive_inputs(phrase: str, additional_secret: str, chain_id: str, account_index: int = 0) -> dict[str, bytes]:
    if type(chain_id) is not str or re.fullmatch(r"[0-9a-f]{96}:[0-9a-f]{96}", chain_id) is None:
        raise ValueError("the full authenticated native chain identity is required")
    if type(account_index) is not int or not 0 <= account_index < 2**31:
        raise ValueError("invalid account index")
    # RFC 5869 HKDF-SHA512 extract; all requested outputs fit one expand block.
    prk = hmac.digest(SALT, bip39_seed(phrase, additional_secret), "sha512")
    prefix = b"SOVEREIGN/native-key/v1\0" + chain_id.encode("ascii") + b"\0" + account_index.to_bytes(4, "big") + b"\0"
    return {name: hmac.digest(prk, prefix + name.encode("ascii") + b"\x01", "sha512")[:length]
            for name, length in SUITES.items()}


class Param(C.Structure):
    _fields_ = [("key", C.c_char_p), ("data_type", C.c_uint), ("data", C.c_void_p),
                ("data_size", C.c_size_t), ("return_size", C.c_size_t)]


def _seeded_key(crypto, algorithm, seed):
    """Use the selected OpenSSL memory backend's default provider only.

    SLH-DSA explicit seeds are documented by OpenSSL as testing-only. This
    implementation is deliberately limited to public-vector qualification.
    Python does not provide guaranteed erasure of all secret intermediates.
    """
    from cryptogenesis._evp import PROP, PTR, _checked
    from cryptogenesis.crypto import CryptoError, KeyPair, MAX_PRIVATE_KEY_BYTES, _algorithm

    if algorithm not in SUITES or type(seed) is not bytes or len(seed) != SUITES[algorithm]:
        raise CryptoError("invalid candidate native seed")
    memory = crypto.memory
    if memory is None:
        raise CryptoError("candidate recovery requires an explicitly selected in-memory backend")
    lib = memory.lib
    for name, restype, argtypes in (
        ("OSSL_PARAM_construct_octet_string", Param, (C.c_char_p, PTR, C.c_size_t)),
        ("OSSL_PARAM_construct_end", Param, ()),
        ("EVP_PKEY_CTX_set_params", C.c_int, (PTR, C.POINTER(Param))),
    ):
        call = getattr(lib, name)
        call.restype, call.argtypes = restype, argtypes
    selected = _algorithm(algorithm)
    buf = C.create_string_buffer(seed)
    try:
        with memory._owned(lib.EVP_PKEY_CTX_new_from_name(None, selected.openssl_name.encode("ascii"), PROP),
                           lib.EVP_PKEY_CTX_free) as context:
            _checked(lib.EVP_PKEY_keygen_init(context))
            params = (Param * 2)(lib.OSSL_PARAM_construct_octet_string(b"seed", buf, len(seed)),
                                 lib.OSSL_PARAM_construct_end())
            _checked(lib.EVP_PKEY_CTX_set_params(context, params))
            key = PTR()
            _checked(lib.EVP_PKEY_generate(context, C.byref(key)))
            with memory._owned(key, lib.EVP_PKEY_free):
                pem = memory._encode(key, public=False)
                public = base64.b64encode(memory._encode(key, public=True)).decode("ascii")
        if not 1 <= len(pem) <= MAX_PRIVATE_KEY_BYTES or not crypto.validate_public_key(algorithm, public):
            raise CryptoError("invalid candidate native key")
        return KeyPair(algorithm, pem, public)
    finally:
        C.memset(buf, 0, len(buf))


def recover_keys(crypto, phrase: str, additional_secret: str, chain_id: str, account_index: int = 0, *,
                 seed_to_key=_seeded_key):
    """Disposable qualification keys only; no existing user seed inputs."""
    return {name: seed_to_key(crypto, name, seed)
            for name, seed in derive_inputs(phrase, additional_secret, chain_id, account_index).items()}


def candidate_account_id(chain_id: str, keys: dict) -> str:
    """Proposed deterministic initial account ID, not a registered account.

    Recovery must use an authenticated chain and confirm the current policy.
    After rotation the original ID remains; this initial-key identity is not
    a discovery protocol for arbitrary prior or rotated credentials.
    """
    if type(chain_id) is not str or re.fullmatch(r"[0-9a-f]{96}:[0-9a-f]{96}", chain_id) is None or set(keys) != set(SUITES):
        raise ValueError("invalid native account identity")
    value = b"SOVEREIGN/native-account/v1\0" + chain_id.encode("ascii")
    for name in SUITES:
        if keys[name].algorithm != name:
            raise ValueError("invalid key suite")
        public = base64.b64decode(keys[name].public_key, validate=True)
        value += b"\0" + name.encode("ascii") + b"\0" + len(public).to_bytes(4, "big") + public
    return hashlib.sha256(value).hexdigest()
