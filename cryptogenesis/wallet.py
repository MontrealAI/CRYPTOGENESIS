"""Local research wallets. Private material is never included in ledger exports."""

from __future__ import annotations

import os
from pathlib import Path
import secrets
import stat
import tempfile

from .codec import MAX_BYTES, canonical, loads
from .crypto import SUPPORTED_ALGORITHMS, DEFAULT_ALGORITHMS, KeyPair, OpenSSLCrypto
from .wallet_storage import regular_fd, sync_directory


class WalletError(ValueError):
    pass


def write_json(path: Path, data: object, *, replace: bool = False, max_bytes: int = MAX_BYTES) -> None:
    """Durably write mode-0600 JSON; initial writes never overwrite an existing file."""
    path = Path(path)
    if path.is_symlink():
        raise WalletError("refusing a symbolic-link destination")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix=".cryptogenesis-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(data, max_bytes=max_bytes) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        if os.name == "nt":
            from . import _winfile

            _winfile.publish(temporary, _winfile.local_path(path), replace=replace)
        elif replace:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
        sync_directory(path.parent)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _read_regular(path: Path, *, private: bool = False, max_bytes: int = MAX_BYTES) -> object:
    path = Path(path)
    # O_NONBLOCK allows a FIFO to be rejected before a blocking read. fstat
    # checks the opened object, avoiding a stat/open type or mode race.
    try:
        descriptor = regular_fd(path, private=private)
    except OSError as exc:
        raise WalletError("cannot open a regular local JSON file") from exc
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise WalletError("JSON input must be a regular file")
        if private and os.name != "nt" and info.st_mode & 0o077:
            raise WalletError("wallet must be a private file with mode 0600")
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            data = stream.read(max_bytes + 1)
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if len(data) > max_bytes:
        raise WalletError("input exceeds the local file size limit")
    return loads(data, max_bytes=max_bytes)


def read_json(path: Path, *, max_bytes: int = MAX_BYTES) -> object:
    return _read_regular(path, max_bytes=max_bytes)


def new_keys(crypto: OpenSSLCrypto, algorithms=DEFAULT_ALGORITHMS) -> dict[str, KeyPair]:
    return {algorithm: crypto.generate(algorithm) for algorithm in algorithms}


def wallet_document(keys: dict[str, KeyPair]) -> dict:
    """Encode a private wallet without writing it to a filesystem."""
    return {"schema": 1, "keys": {
        algorithm: {"public_key": key.public_key, "private_pem": key.private_pem.decode("ascii")}
        for algorithm, key in keys.items()
    }}


def save_wallet(path: Path, keys: dict[str, KeyPair], *, replace: bool = False) -> None:
    write_json(path, wallet_document(keys), replace=replace)


def load_wallet(path: Path, crypto: OpenSSLCrypto, *, only_algorithm: str | None = None) -> dict[str, KeyPair]:
    return validate_wallet(_read_regular(Path(path), private=True), crypto, only_algorithm=only_algorithm)


def validate_wallet(data: object, crypto: OpenSSLCrypto, *, only_algorithm: str | None = None) -> dict[str, KeyPair]:
    """Validate stored wallet material and prove its public/private association."""
    if type(data) is not dict or set(data) != {"schema", "keys"} or type(data["schema"]) is not int or data["schema"] != 1:
        raise WalletError("invalid wallet schema")
    raw = data["keys"]
    if type(raw) is not dict or not 1 <= len(raw) <= len(SUPPORTED_ALGORITHMS):
        raise WalletError("invalid wallet keys")
    if only_algorithm is not None and set(raw) != {only_algorithm}:
        raise WalletError("signing wallet must contain only the selected family key")
    result = {}
    for algorithm, item in raw.items():
        if algorithm not in SUPPORTED_ALGORITHMS or type(item) is not dict or set(item) != {"public_key", "private_pem"}:
            raise WalletError("invalid wallet key record")
        if type(item["private_pem"]) is not str or not item["private_pem"].isascii() or len(item["private_pem"]) > 32768:
            raise WalletError("invalid private key encoding")
        if not crypto.validate_public_key(algorithm, item["public_key"]):
            raise WalletError("invalid public key")
        key = KeyPair(algorithm, item["private_pem"].encode("ascii"), item["public_key"])
        # A local load proves that the declared public key matches the private key.
        challenge = b"CRYPTOGENESIS/wallet-load/v1/" + secrets.token_bytes(32)
        signature = crypto.sign(key, challenge)
        if not crypto.verify(algorithm, key.public_key, signature, challenge):
            raise WalletError("private and public keys do not match")
        result[algorithm] = key
    return result


def sign_message(crypto: OpenSSLCrypto, keys: dict[str, KeyPair], message: bytes,
                 *, retired=(), policy: dict | None = None) -> dict[str, str]:
    """Sign only with keys authorized by the current policy and unretired family."""
    return {
        algorithm: crypto.sign(key, message)
        for algorithm, key in keys.items()
        if SUPPORTED_ALGORITHMS[algorithm].family not in retired
        and (policy is None or policy["keys"].get(algorithm) == key.public_key)
    }
