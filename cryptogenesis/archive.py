"""Streaming public archives: pinned genesis plus independently verified blocks."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import stat
import tempfile

from .codec import MAX_BYTES, canonical, loads
from .ledger import Ledger
from .node import NodeError
from .wallet_storage import sync_directory


@dataclass(frozen=True)
class ArchivePin:
    """An independently approved v1 snapshot, never limits read from its header."""
    digest: str
    size: int
    height: int

    def __post_init__(self):
        if (type(self.digest) is not str or len(self.digest) != 64
                or set(self.digest) - set("0123456789abcdef") or self.digest == "0"*64
                or type(self.size) is not int or type(self.height) is not int
                or not 0 <= self.height <= self.size - 2 or self.size >= 2**63):
            raise NodeError("invalid archive pin")

    @classmethod
    def parse(cls, values):
        digest, size, height = values
        return cls(digest, int(size), int(height))


def _limits(snapshot):
    if snapshot is None:
        return 64 * 1024 * 1024, 10000
    if type(snapshot) is not ArchivePin:
        raise NodeError("expected an approved archive pin")
    return snapshot.size, snapshot.height


def _finish(snapshot, size, height, digest):
    if snapshot is not None and (size, height, digest.hexdigest()) != (
            snapshot.size, snapshot.height, snapshot.digest):
        raise NodeError("archive differs from approved snapshot")


def write_archive(path: Path, genesis: dict, blocks, *, crypto=None, ledger_type=Ledger, snapshot=None):
    """A pinned reconstruction also accepts one-pass block iterators."""
    limit, count = _limits(snapshot)
    digest = sha256()
    if snapshot is None and (type(blocks) is not list or len(blocks) > count):
        raise NodeError("invalid archive block list")
    ledger = ledger_type(genesis, crypto=crypto)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.exists() or path.is_symlink():
        raise NodeError("archive destination already exists")
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".archive-")
    try:
        with os.fdopen(descriptor, "wb") as stream:
            header = canonical({"format": "cryptogenesis.archive.v1", "genesis": genesis}) + b"\n"
            stream.write(header)
            digest.update(header)
            size = len(header)
            for index, block in enumerate(blocks):
                if index >= count:
                    raise NodeError("archive exceeds block verification budget")
                ledger.commit(block)
                line = canonical(block) + b"\n"
                size += len(line)
                if size > limit:
                    raise NodeError("research archive exceeds verification budget")
                stream.write(line)
                digest.update(line)
            footer = canonical({"format": "cryptogenesis.archive.end.v1", "height": ledger.height,
                                "tip": ledger.tip, "chain_id": ledger.chain_id}) + b"\n"
            if size + len(footer) > limit:
                raise NodeError("research archive exceeds verification budget")
            digest.update(footer)
            _finish(snapshot, size + len(footer), ledger.height, digest)
            stream.write(footer)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        sync_directory(path.parent)
    finally:
        os.unlink(temporary)


def verify_archive(path: Path, *, expected_chain_id=None, expected_tip=None, checkpoint=None,
                   crypto=None, observe_state=None, ledger_type=Ledger, snapshot=None):
    """Replay every block. Observers are provisional until this function returns."""
    limit, count = _limits(snapshot)
    digest = sha256()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise NodeError("archive must be a regular file") from exc
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise NodeError("archive must be a regular file")
        if snapshot and os.fstat(stream.fileno()).st_size != limit:
            raise NodeError("archive size differs from approved snapshot")
        first = stream.readline(min(MAX_BYTES + 2, limit + 1))
        digest.update(first)
        if len(first) > limit or not first.endswith(b"\n"):
            raise NodeError("incomplete archive header")
        header = loads(first[:-1])
        if type(header) is not dict or set(header) != {"format", "genesis"} or header["format"] != "cryptogenesis.archive.v1":
            raise NodeError("invalid archive header")
        ledger = ledger_type(header["genesis"], crypto=crypto)
        if checkpoint is not None:
            if (type(checkpoint) is not dict or set(checkpoint) != {"schema", "chain_id", "height", "block_id"}
                    or type(checkpoint["schema"]) is not int or checkpoint["schema"] != 1
                    or type(checkpoint["height"]) is not int or checkpoint["height"] < 0
                    or checkpoint["chain_id"] != ledger.chain_id
                    or type(checkpoint["block_id"]) is not str):
                raise NodeError("invalid trusted checkpoint")
            if checkpoint["height"] == 0 and checkpoint["block_id"] != ledger.tip:
                raise NodeError("genesis checkpoint does not match")
        if expected_chain_id is not None and ledger.chain_id != expected_chain_id:
            raise NodeError("archive does not match the trusted genesis commitment")
        if observe_state is not None:
            observe_state(ledger, None)
        size = len(first)
        complete = False
        for index in range(count + 1):
            line = stream.readline(min(MAX_BYTES + 2, limit - size + 1))
            digest.update(line)
            if not line:
                break
            size += len(line)
            if size > limit:
                raise NodeError("research archive exceeds verification budget")
            if not line.endswith(b"\n"):
                raise NodeError("truncated or oversized archive block")
            item = loads(line[:-1])
            if type(item) is dict and item.get("format") == "cryptogenesis.archive.end.v1":
                if (set(item) != {"format", "height", "tip", "chain_id"}
                        or type(item["height"]) is not int or item["height"] != ledger.height
                        or item["tip"] != ledger.tip or item["chain_id"] != ledger.chain_id):
                    raise NodeError("archive footer does not match verified contents")
                if stream.read(1):
                    raise NodeError("archive contains content after its completion record")
                complete = True
                break
            if index == count:
                raise NodeError("research archive exceeds block verification budget")
            ledger.commit(item)
            if checkpoint is not None and ledger.height == checkpoint["height"] and ledger.tip != checkpoint["block_id"]:
                raise NodeError("archive diverges from the trusted recent checkpoint")
            if observe_state is not None:
                observe_state(ledger, item)
        if not complete:
            raise NodeError("archive is incomplete: completion record is missing")
    if checkpoint is not None and ledger.height < checkpoint["height"]:
        raise NodeError("archive stops before the trusted recent checkpoint")
    if expected_tip is not None and ledger.tip != expected_tip:
        raise NodeError("archive does not match the trusted final checkpoint")
    _finish(snapshot, size, ledger.height, digest)
    return ledger
