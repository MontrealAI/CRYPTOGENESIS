"""Read-only Linux review of a frozen desktop TEST outbox and native seals.

The operator supplies an independently trusted chain, height and tip. No
wallet is opened. No generated key, lock, destination, gateway or retry.
"""
import argparse
from collections import Counter
import os
from pathlib import Path
import re
import stat
import sys

from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import block_id
from cryptogenesis.submission import reserved_nonces, transaction_id
from cryptogenesis.wallet import read_json
from qualification.native_history import NativeHistory, seal_reader

_ID = re.compile("[a-f0-9]{64}")
_TEMP = re.compile(r"[.]cryptogenesis-[a-z0-9_]{8}")
_NAMED = re.compile(r"([a-f0-9]{64})[.]json")


class Hold(ValueError):
    """Never infer a negative dispatch decision from incomplete evidence."""


def need(condition):
    if not condition:
        raise Hold("TEST outbox review incomplete")


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _directory(path):
    # Do not traverse a symlink in a parent component either.
    path = Path(path)
    need(path.is_absolute() and path.anchor == "/" and ".." not in path.parts)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for part in path.parts[1:]:
            nxt = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = nxt
        info = os.fstat(fd)
        need(info.st_uid == os.geteuid() and not info.st_mode & 0o077)
        return fd
    except BaseException:
        os.close(fd)
        raise


def _read(fd, name):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    src = os.open(name, flags, dir_fd=fd)
    try:
        info = os.fstat(src)
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid())
        need(stat.S_IMODE(info.st_mode) == 0o600 and 0 < info.st_size <= MAX_BYTES + 1)
        with os.fdopen(src, "rb", closefd=False) as stream:
            raw = stream.read(MAX_BYTES + 2)
        need(len(raw) == info.st_size and _stamp(os.fstat(src)) == _stamp(info))
        return info, raw
    finally:
        os.close(src)


def _inventory(path, chain):
    fd = _directory(path)
    try:
        before = _stamp(os.fstat(fd))
        records, stats, links = {}, {}, Counter()
        names = sorted(os.listdir(fd))
        # The wallet caps named entries. A crash can leave additional
        # unnamed transfers even when the named slots have since filled.
        need(names and sum(bool(_NAMED.fullmatch(n)) for n in names) <= 128)
        for name in names:
            named = _NAMED.fullmatch(name)
            need(named or _TEMP.fullmatch(name))
            info, raw = _read(fd, name)
            stats[name] = _stamp(info)
            links[info.st_dev, info.st_ino] += 1
            need(raw.endswith(b"\n"))
            item = loads(raw[:-1])
            need(canonical(item) + b"\n" == raw)
            identity = transaction_id(item)
            need(not named or named[1] == identity)
            need(item["body"]["chain_id"] == chain and item["body"]["kind"] == "transfer")
            record = records.setdefault(identity, {"raw": raw, "names": []})
            need(record["raw"] == raw)
            record["names"].append(name)
        need(sorted(os.listdir(fd)) == names)
        for name, marker in stats.items():
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            need(_stamp(info) == marker and info.st_nlink == links[info.st_dev, info.st_ino])
        need(before == _stamp(os.fstat(fd)))
        return before, stats, records
    finally:
        os.close(fd)


def _review(pending, genesis, seals, chain, height, tip, expected):
    # A copied file or external ID is not a certificate. Never accept a
    # reduced block-only archive in place of a native round transcript.
    need(genesis.get("native_asset", {}).get("symbol") == "TEST")
    need(type(height) is int and height >= 0)
    snapshot = _inventory(pending, chain)
    records = snapshot[2]
    if expected is not None:
        need(type(expected) in (list, tuple) and all(type(i) is str and _ID.fullmatch(i) for i in expected))
        need(len(expected) == len(set(expected)) and set(expected) == set(records))
    history = NativeHistory(genesis, chain, seal_reader(seals), retain_blocks=False)
    receipts = {}

    def observe(block):
        for item in block["body"]["transactions"]:
            identity = transaction_id(item)
            if identity in records:
                need(identity not in receipts and canonical(item) + b"\n" == records[identity]["raw"])
                receipts[identity] = {"height": block["body"]["height"], "block_id": block_id(block["body"])}

    try:
        ledger, _ = history.advance(height, tip, apply=observe)
        rows, occupied = [], set()
        for identity, record in sorted(records.items()):
            item = loads(record["raw"][:-1])
            if identity not in receipts:
                # Validate signatures and intent, without committing anything.
                # If an unrelated operation consumed this nonce, stay on hold.
                preview_at_head(ledger, [item])
            for slot in reserved_nonces(item["body"]):
                need(slot not in occupied)
                occupied.add(slot)
            names = record["names"]
            rows.append(dict(id=identity, listed=identity + ".json" in names,
                             file_names=len(names), receipt=receipts.get(identity)))
        # Reopen the entire path after replay. Detect changes even when a
        # filename survives and the replacement has the same bytes.
        need(snapshot == _inventory(pending, chain))
        status = "inventory-only" if expected is None else ("matched" if len(receipts) == len(records) else "unresolved")
        return dict(status=status,
                    chain=chain, height=height, tip=tip, records=rows,
                    retry=False, live=False, dispatch="unknown")
    finally:
        history.close()


def review(pending, genesis, seals, chain, height, tip, *, expected=None):
    """Only the complete checked result carries historical receipt data."""
    try:
        return _review(pending, genesis, seals, chain, height, tip, expected)
    except (OSError, ValueError, TypeError, LookupError, AttributeError, ArithmeticError, RuntimeError):
        return dict(status="hold", retry=False, live=False, dispatch="unknown")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pending", type=Path)
    parser.add_argument("genesis", type=Path)
    parser.add_argument("seals", type=Path)
    parser.add_argument("--chain", required=True)
    parser.add_argument("--height", type=int, required=True)
    parser.add_argument("--tip", required=True)
    parser.add_argument("--expected", action="append", help="repeat for each independently retained ID")
    args = parser.parse_args()
    try:
        genesis = read_json(args.genesis)
    except (OSError, ValueError):
        genesis = None
    result = review(args.pending, genesis, args.seals, args.chain, args.height, args.tip, expected=args.expected)
    print(canonical(result).decode("ascii"))
    return 0 if result["status"] == "matched" else 2


if __name__ == "__main__":
    sys.exit(main())
