"""Disposable LIGHT publisher boundary, restricted to already certified H6/H7 proofs.

No network, operator paths or keys. Input control pins come from a separate
pipe on restore. One immutable record per predecessor in private test storage.
"""
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import time

LIMIT = 16 << 20
PARTS = ("seals", "receipts", "checkpoints")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def exact(raw):
    obj = json.loads(raw)
    require(encode(obj) == raw, "noncanonical")
    return obj


def cid(raw):
    digest = b"\x01\x55\x12\x20" + sha256(raw).digest()
    return "b" + base64.b32encode(digest).decode().lower().rstrip("=")


def guard(control):
    now = int(time.time())
    require(type(control["stop"]) is int and now < control["stop"], "STOP")
    return now


def rebuild(payload):
    """Recompute every chunk from the public parts instead of trusting feed links."""
    n = len(payload["seals"])
    require(n in (6, 7) and all(len(payload[k]) == n for k in PARTS), "parts")
    profile = cid(payload["profile"].encode())
    previous = None
    for i in range(n):
        chunk = dict(schema="node-native-chunk-1", height=i+1, profile=profile, previous=previous)
        for key in PARTS:
            chunk[key] = cid(payload[key][i].encode())
        previous = cid(encode(chunk))
    return previous, chunk


def verify(control, record):
    now = guard(control)
    source, frames = record["source"], record["frames"]
    require(set(record) == {"source", "frames"} and len(frames) == 4, "record")
    old, prior = rebuild(source)
    require(old == control["parent"], "parent")
    header = frames[0].encode()
    require(len(header) <= 16384 and sha256(header).hexdigest() == control["ack"], "header")
    body = exact(header)
    names = body["objects"]
    require(len(names) == 3 and names == sorted(set(names)), "inventory")
    changes = {}
    for name, frame in zip(names, frames[1:], strict=True):
        data = frame.encode()
        require(0 < len(data) <= 1048576 and cid(data) == name, "object")
        changes[name] = data
    entry, = body["feed"]["entries"]
    updated = exact(changes[entry["cid"]])
    require(updated == dict(prior, checkpoints=updated["checkpoints"], receipts=updated["receipts"])
            and set(changes) == {entry["cid"], updated["checkpoints"], updated["receipts"]},
            "immutable history")
    checkpoint = exact(changes[updated["checkpoints"]])
    require(sha256(encode(checkpoint)).hexdigest() == control["checkpoint"], "checkpoint")
    from tip_renewal import verify_extension
    renewed, report = verify_extension(source, checkpoint, floor=control["floor"],
                                       current=control["current"], now=now, stop=control["stop"])
    new, chunk = rebuild(renewed)
    pins = control["current"]
    expected = dict(chain=pins["chain"], height=report["height"], cid=new,
                    tip=pins["tip"], ids=[report["txid"]])
    feed = dict(schema="node-native-feed-2", entries=[expected])
    require(encode(body) == encode(dict(feed=feed, objects=names)) and new != old
            and encode(chunk) == changes[new]
            and renewed["receipts"][-1].encode() == changes[chunk["receipts"]], "settlement")
    guard(control)
    return frames


def install(slot, raw, control, interrupt):
    """No replace. A process loss before the link leaves no committed record."""
    fd, temp = tempfile.mkstemp(dir=".", prefix=".prepared-")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(raw)
            out.flush()
            os.fsync(out.fileno())
        guard(control)
        if interrupt == "before":
            os._exit(74)
        try:
            os.link(temp, slot)
        except FileExistsError:
            raise ValueError("spent predecessor") from None
    finally:
        os.unlink(temp)
    fd = os.open(".", os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if interrupt == "after":
        os._exit(75)


def read(slot):
    with os.fdopen(os.open(slot, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as src:
        info = os.fstat(src.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                and stat.S_IMODE(info.st_mode) == 0o600 and info.st_nlink == 1
                and 0 < info.st_size <= LIMIT, "file")
        raw = src.read(LIMIT + 1)
        require(len(raw) == info.st_size, "size")
    return exact(raw)


def main():
    os.umask(0o077)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raw = sys.stdin.buffer.read(LIMIT+1)
    require(0 < len(raw) <= LIMIT and __debug__, "size")
    request = exact(raw)
    control = request["control"]
    guard(control)
    parent = control["parent"]
    require(len(parent) == 59 and parent.startswith("b") and
            not set(parent) - set("abcdefghijklmnopqrstuvwxyz234567"), "link")
    slot = Path(parent + ".public")
    mode = request["mode"]
    if mode in ("commit", "before", "after"):
        record = request["record"]
        verify(control, record)
        install(slot, encode(record), control, mode)
        guard(control)
        sys.stdout.buffer.write(control["ack"].encode())
    else:
        require(mode == "recover" and set(request) == {"mode","control"}, "mode")
        frames = verify(control, read(slot))
        guard(control)
        sys.stdout.buffer.write(encode(frames))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError, IndexError) as exc:
        # Fixed diagnostic classes only. Never emit a request or a proof.
        if type(exc) is ValueError and str(exc) in (
            "STOP", "spent predecessor", "noncanonical", "parent", "object",
            "checkpoint", "header", "immutable history", "settlement"):
            print(str(exc), file=sys.stderr)
        else:
            print("refused", file=sys.stderr)
        sys.exit(78)
