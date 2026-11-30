"""Bounded wallet encryption using libsodium's Argon2id and XChaCha20 APIs."""

from __future__ import annotations

from base64 import b64encode
import ctypes
from functools import lru_cache
from pathlib import Path
import secrets

from .codec import MAX_STRING, canonical, loads
from .crypto import OpenSSLCrypto, _decode_base64, _sodium
from .wallet import WalletError, load_wallet, read_json, save_wallet, validate_wallet, wallet_document, write_json

_PROFILE = {
    "schema": "cryptogenesis.wallet-backup.v1",
    "kdf": "argon2id13",
    "ops_limit": 3,
    "memory_bytes": 256 * 1024 * 1024,
    "cipher": "xchacha20-poly1305-ietf",
}
_KEY_BYTES = 32
_SALT_BYTES = 16
_NONCE_BYTES = 24
_TAG_BYTES = 16
_MAX_CIPHERTEXT = (MAX_STRING // 4) * 3


@lru_cache(maxsize=1)
def _backend() -> ctypes.CDLL:
    sodium = _sodium()
    p, n, length = ctypes.c_void_p, ctypes.c_ulonglong, ctypes.POINTER(ctypes.c_ulonglong)
    try:
        sodium.crypto_pwhash_alg_argon2id13.argtypes = []
        sodium.crypto_pwhash_alg_argon2id13.restype = ctypes.c_int
        sodium.crypto_pwhash.argtypes = [p, n, p, n, p, n, ctypes.c_size_t, ctypes.c_int]
        sodium.crypto_pwhash.restype = ctypes.c_int
        sodium.crypto_aead_xchacha20poly1305_ietf_encrypt.argtypes = [p, length, p, n, p, n, p, p, p]
        sodium.crypto_aead_xchacha20poly1305_ietf_encrypt.restype = ctypes.c_int
        sodium.crypto_aead_xchacha20poly1305_ietf_decrypt.argtypes = [p, length, p, p, n, p, n, p, p]
        sodium.crypto_aead_xchacha20poly1305_ietf_decrypt.restype = ctypes.c_int
        sodium.sodium_memzero.argtypes = [p, ctypes.c_size_t]
        sodium.sodium_memzero.restype = None
    except AttributeError as exc:
        raise WalletError("libsodium does not expose the wallet backup algorithms") from exc
    return sodium


def _passphrase(value: str) -> bytes:
    if type(value) is not str or not 16 <= len(value) <= 1024:
        raise WalletError("backup passphrase must contain 16 to 1024 characters")
    try:
        return value.encode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise WalletError("backup passphrase must be valid Unicode") from exc


def _key(sodium: ctypes.CDLL, password: bytes, salt: bytes) -> ctypes.Array:
    key = ctypes.create_string_buffer(_KEY_BYTES)
    status = sodium.crypto_pwhash(key, _KEY_BYTES, password, len(password), salt,
                                 _PROFILE["ops_limit"], _PROFILE["memory_bytes"],
                                 sodium.crypto_pwhash_alg_argon2id13())
    if status != 0:
        sodium.sodium_memzero(key, _KEY_BYTES)
        raise WalletError("Argon2id could not derive a backup key")
    return key


def _encoded(value: bytes) -> str:
    return b64encode(value).decode("ascii")


def _seal(plaintext: bytes, passphrase: str) -> dict:
    if not 1 <= len(plaintext) <= _MAX_CIPHERTEXT - _TAG_BYTES:
        raise WalletError("serialized wallet exceeds the backup size limit")
    password = _passphrase(passphrase)
    salt = secrets.token_bytes(_SALT_BYTES)
    nonce = secrets.token_bytes(_NONCE_BYTES)
    header = {**_PROFILE, "salt": _encoded(salt), "nonce": _encoded(nonce)}
    associated = canonical(header)
    sodium = _backend()
    key = _key(sodium, password, salt)
    try:
        size = len(plaintext) + _TAG_BYTES
        ciphertext = ctypes.create_string_buffer(size)
        written = ctypes.c_ulonglong()
        ok = sodium.crypto_aead_xchacha20poly1305_ietf_encrypt(
            ciphertext, ctypes.byref(written), plaintext, len(plaintext),
            associated, len(associated), None, nonce, key,
        )
        if ok != 0 or written.value != size:
            raise WalletError("wallet backup encryption failed")
        return {**header, "ciphertext": _encoded(ciphertext.raw)}
    finally:
        sodium.sodium_memzero(key, _KEY_BYTES)


def _open(backup: object, passphrase: str) -> dict:
    fields = set(_PROFILE) | {"salt", "nonce", "ciphertext"}
    if type(backup) is not dict or set(backup) != fields:
        raise WalletError("invalid encrypted wallet backup fields")
    if canonical({name: backup[name] for name in _PROFILE}) != canonical(_PROFILE):
        raise WalletError("unsupported encrypted wallet backup profile")
    salt = _decode_base64(backup["salt"], _SALT_BYTES)
    nonce = _decode_base64(backup["nonce"], _NONCE_BYTES)
    ciphertext = _decode_base64(backup["ciphertext"], _MAX_CIPHERTEXT)
    if len(salt) != _SALT_BYTES or len(nonce) != _NONCE_BYTES or len(ciphertext) <= _TAG_BYTES:
        raise WalletError("invalid encrypted wallet backup lengths")
    associated = canonical({name: item for name, item in backup.items() if name != "ciphertext"})
    password = _passphrase(passphrase)
    sodium = _backend()
    size = len(ciphertext) - _TAG_BYTES
    plaintext = ctypes.create_string_buffer(size)
    key = _key(sodium, password, salt)
    try:
        written = ctypes.c_ulonglong()
        ok = sodium.crypto_aead_xchacha20poly1305_ietf_decrypt(
            plaintext, ctypes.byref(written), None, ciphertext, len(ciphertext),
            associated, len(associated), nonce, key,
        )
        if ok != 0 or written.value != size:
            raise WalletError("wallet backup authentication failed")
        return loads(plaintext.raw)
    finally:
        sodium.sodium_memzero(key, _KEY_BYTES)
        sodium.sodium_memzero(plaintext, size)


def backup_wallet(wallet: Path, output: Path, passphrase: str) -> None:
    """Validate a local wallet and write an authenticated encrypted copy."""
    keys = load_wallet(wallet, OpenSSLCrypto())
    write_json(output, _seal(canonical(wallet_document(keys)), passphrase))


def restore_wallet(backup: Path, output: Path, passphrase: str) -> None:
    """Decrypt and validate every key before writing a new private wallet."""
    keys = validate_wallet(_open(read_json(backup), passphrase), OpenSSLCrypto())
    save_wallet(output, keys)
