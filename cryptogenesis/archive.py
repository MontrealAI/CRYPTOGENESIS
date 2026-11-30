"""Streaming public archives: pinned genesis plus independently verified blocks."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile

from .codec import MAX_BYTES, canonical, loads
from .ledger import Ledger
from .node import NodeError


def write_archive(path: Path, genesis: dict, blocks: list[dict]):
    if type(blocks) is not list or len(blocks) > 10000:
        raise NodeError("invalid archive block list")
    ledger = Ledger(genesis)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.exists() or path.is_symlink():
        raise NodeError("archive destination already exists")
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".archive-")
    try:
        with os.fdopen(descriptor, "wb") as stream:
            header = canonical({"format": "cryptogenesis.archive.v1", "genesis": genesis}) + b"\n"
            stream.write(header)
            size = len(header)
            for block in blocks:
                ledger.commit(block)
                line = canonical(block) + b"\n"
                size += len(line)
                if size > 64 * 1024 * 1024:
                    raise NodeError("research archive exceeds verification budget")
                stream.write(line)
            footer = canonical({"format": "cryptogenesis.archive.end.v1", "height": ledger.height,
                                "tip": ledger.tip, "chain_id": ledger.chain_id}) + b"\n"
            if size + len(footer) > 64 * 1024 * 1024:
                raise NodeError("research archive exceeds verification budget")
            stream.write(footer)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        parent = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    finally:
        os.unlink(temporary)


def verify_archive(path: Path, *, expected_chain_id=None, expected_tip=None, checkpoint=None, crypto=None):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise NodeError("archive must be a regular file")
    with path.open("rb") as stream:
        first = stream.readline(MAX_BYTES + 2)
        if not first.endswith(b"\n"):
            raise NodeError("incomplete archive header")
        header = loads(first[:-1])
        if type(header) is not dict or set(header) != {"format", "genesis"} or header["format"] != "cryptogenesis.archive.v1":
            raise NodeError("invalid archive header")
        ledger = Ledger(header["genesis"], crypto=crypto)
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
        size = len(first)
        complete = False
        for index in range(10001):
            line = stream.readline(MAX_BYTES + 2)
            if not line:
                break
            size += len(line)
            if size > 64 * 1024 * 1024:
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
            if index == 10000:
                raise NodeError("research archive exceeds block verification budget")
            ledger.commit(item)
            if checkpoint is not None and ledger.height == checkpoint["height"] and ledger.tip != checkpoint["block_id"]:
                raise NodeError("archive diverges from the trusted recent checkpoint")
        if not complete:
            raise NodeError("archive is incomplete: completion record is missing")
    if checkpoint is not None and ledger.height < checkpoint["height"]:
        raise NodeError("archive stops before the trusted recent checkpoint")
    if expected_tip is not None and ledger.tip != expected_tip:
        raise NodeError("archive does not match the trusted final checkpoint")
    return ledger
