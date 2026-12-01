"""Atomic, content-addressed local storage for public research evidence."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import stat
import tempfile

from .codec import canonical, loads

HEX = re.compile(r"[a-f0-9]{64}\Z")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_bounded(path, limit):
    flags = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > limit:
            raise ValueError("research input must be a bounded regular file")
        raw = stream.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("research input is empty or too large")
    return raw


def directory(path):
    if path.is_symlink():
        raise ValueError("research state directories cannot be symbolic links")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def retain(root, data):
    return _put(root, canonical(data), ".json")


def retain_bytes(root, payload):
    """Keep the exact public source body under its SHA-256 without interpreting it."""
    return _put(root, payload, ".bin")


def _put(root, payload, suffix):
    root = directory(root)
    identity = sha256(payload)
    final = root / (identity + suffix)
    fd, temporary = tempfile.mkstemp(prefix=".record-", dir=root)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, final)
        except FileExistsError:
            if read_bounded(final, len(payload)) != payload:
                raise ValueError("retained record fails content verification")
        descriptor = os.open(root, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return identity


def retained(root, receipt):
    if type(receipt) is not str or HEX.fullmatch(receipt) is None:
        raise ValueError("use an independently retained SHA-256 receipt")
    content = read_bounded(root / (receipt + ".json"), 512 * 1024)
    if sha256(content) != receipt:
        raise ValueError("retained record fails content verification")
    return loads(content)
