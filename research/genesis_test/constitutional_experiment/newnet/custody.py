"""Local, single-host TEST protection. Does not fence a clone on a second host."""
import ctypes
import errno
import fcntl
import os
import secrets
from pathlib import Path
from tempfile import NamedTemporaryFile

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptogenesis.codec import canonical, loads
from cryptogenesis.crypto import KeyPair, OpenSSLCrypto
from cryptogenesis.ledger import make_policy, PQ_ONLY_ALGORITHMS
from . import profile as p


def require(condition, text):
    if not condition:
        raise ValueError(text)


def publish(path, raw):
    """Create once, without exposing a partial file or overwriting an earlier record."""
    # Linux renameat2(RENAME_NOREPLACE) leaves one link even if the process
    # stops immediately after publication. Only a private temporary may remain.
    move = ctypes.CDLL(None, use_errno=True).renameat2
    move.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    move.restype = ctypes.c_int
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        staged = Path(temp.name)
        temp.write(raw)
        temp.flush()
        os.fsync(temp.fileno())
    try:
        if move(-100, os.fsencode(staged), -100, os.fsencode(path), 1):
            error = ctypes.get_errno()
            if error != errno.EEXIST:
                raise OSError(error, os.strerror(error))
            require(path.read_bytes() == raw, "different record at reserved location")
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        staged.unlink(missing_ok=True)


def roles(seat):
    i = p.NODES.index(seat)
    names = (seat,) + p.WITNESSES[i:i + 1]
    # The workload driver can use only the three disposable exercise roles.
    driver = (p.HOLDER, "founder", "builder")
    if i == 0:
        return names + driver
    remaining = tuple(r for r in p.TEST_ROLES if r not in driver)
    return names + remaining[i-1::3]


class LocalSeat:
    def __init__(self, seat, data, wrapping, *, initialize=False):
        require(seat in p.NODES, "unknown TEST node")
        require(not data.samefile(wrapping), "separate wrapping storage required")
        self.name, self.path = seat, data
        self.lock = (data / "local.lock").open("ab")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.lock.close()
            raise ValueError("TEST signer already running") from None
        self.crypto = OpenSSLCrypto()
        vault, key = data / "vault", wrapping / "key"
        aad = canonical([p.SCHEMA, seat, "test-only-v1"])
        if initialize:
            require(not any(wrapping.iterdir()) and set(data.iterdir()) == {data / "local.lock"},
                    "refuse reinitialization or incomplete custody")
            material = {}
            for role in roles(seat):
                pairs = [self.crypto.generate(a) for a in PQ_ONLY_ALGORITHMS]
                material[role] = [[k.algorithm, k.private_pem.decode("ascii"), k.public_key] for k in pairs]
            secret, nonce = AESGCM.generate_key(bit_length=256), secrets.token_bytes(12)
            publish(key, secret)
            publish(vault, nonce + AESGCM(secret).encrypt(nonce, canonical(material), aad))
        encrypted = vault.read_bytes()
        self.box = AESGCM(key.read_bytes())
        unpacked = loads(self.box.decrypt(encrypted[:12], encrypted[12:], aad))
        require(set(unpacked) == set(roles(seat)), "different role inventory")
        self.keys = {r: [KeyPair(a, private.encode("ascii"), public) for a, private, public in rows]
                     for r, rows in unpacked.items()}
        self.policies = {r: make_policy(keys) for r, keys in self.keys.items()}
        self.chain = None

    def bind(self, chain):
        publish(self.path / "chain", canonical(chain))
        self.chain = chain

    def sign(self, role, height, message):
        require(self.chain is not None and role in (self.name,) + p.WITNESSES +
                (p.HOLDER, "founder", "builder") and role in self.keys, "unauthorized TEST role")
        target = self.path / f"proof-{height}-{role}"
        aad = canonical([p.SCHEMA, self.chain, height, role, p.sha(message)])
        # Persist the permitted intent first. Recover only that exact intent after interruption.
        publish(self.path / f"intent-{height}-{role}", aad)
        if not target.exists():
            result = {k.algorithm: self.crypto.sign(k, message) for k in self.keys[role]}
            nonce = secrets.token_bytes(12)
            publish(target, nonce + self.box.encrypt(nonce, canonical(result), aad))
        sealed = target.read_bytes()
        return loads(self.box.decrypt(sealed[:12], sealed[12:], aad))

    def close(self):
        self.lock.close()
