"""Indexed, bounded compressed native seals for a reviewed post-checkpoint storage era."""

from contextlib import closing
from hashlib import sha384
from pathlib import Path
import os
import sqlite3
from tempfile import TemporaryDirectory
import zlib

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import LedgerError, _integer, _object, block_id
from cryptogenesis.wallet import read_json

NAME = "certified-v2.sqlite3"
TABLE = """CREATE TABLE seals(height INTEGER PRIMARY KEY, chain TEXT NOT NULL, parent TEXT NOT NULL,
            tip TEXT NOT NULL, digest BLOB NOT NULL, bytes INTEGER NOT NULL, frame BLOB NOT NULL)"""


def _db(path, *, write=False):
    if path.is_symlink() or not path.is_file():
        raise LedgerError("native seal store requires a regular database")
    db = sqlite3.connect(path.absolute().as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True)
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_BYTES + 32_768)
    db.execute("PRAGMA trusted_schema=OFF")
    return db


def _row(height, record):
    _object(record, {"source", "seal"}, "retained certified record")
    if record["source"] not in ("local-quorum", "peer-sync"):
        raise LedgerError("unknown certified record source")
    body = record["seal"]["native_block"]["body"]
    if _integer(body["height"], 1, label="stored certified height") != height:
        raise LedgerError("retained block does not match its storage height")
    raw = canonical(record)
    return (height, body["chain_id"], body["parent_hash"], block_id(body), sha384(raw).digest(),
            len(raw), zlib.compress(raw, level=6))


def _insert(db, row):
    previous = db.execute("SELECT chain,parent,tip,digest,bytes,frame FROM seals WHERE height=?", (row[0],)).fetchone()
    if previous is None:
        db.execute("INSERT INTO seals VALUES(?,?,?,?,?,?,?)", row)
    elif previous[:5] != row[1:6]:
        raise LedgerError("a conflicting certified record occupies this height")
    elif previous[5] != row[6]:
        # Valid zlib encoders may differ. A retry may reuse only intact, matching logical bytes.
        decode(previous[5], previous[4], previous[3])


def write(root, height, record):
    root = Path(root)
    root.mkdir(mode=0o700, exist_ok=True)
    if root.is_symlink():
        raise LedgerError("native seals require a real directory")
    target = root / NAME
    if (root / f"{height:08d}.json").exists():
        raise LedgerError("a certified height cannot occupy both storage formats")
    row = _row(height, record)
    if not target.exists():
        # Publish the first fully committed database atomically, then retain one writer per peer.
        with TemporaryDirectory(dir=root) as temporary:
            staged = Path(temporary) / NAME
            staged.touch(mode=0o600)
            with closing(_db(staged, write=True)) as db, db:
                db.execute(TABLE)
                _insert(db, row)
            try:
                os.link(staged, target)
            except FileExistsError:
                pass
            else:
                directory = os.open(root, os.O_DIRECTORY | os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
                return
    with closing(_db(target, write=True)) as db, db:
        _insert(db, row)


def heights(root):
    target = root / NAME
    if not target.exists():
        return []
    with closing(_db(target)) as db:
        return [row[0] for row in db.execute("SELECT height FROM seals ORDER BY height")]


def decode(frame, length, checksum):
    if (type(length) is not int or not 1 <= length <= MAX_BYTES or type(frame) is not bytes
            or len(frame) > MAX_BYTES + 8192):
        raise LedgerError("compressed certified record exceeds the wire budget")
    inflater = zlib.decompressobj()
    try:
        raw = inflater.decompress(frame, length + 1)
    except zlib.error as error:
        raise LedgerError("invalid compressed certificate") from error
    if (len(raw) != length or not inflater.eof or inflater.unused_data or inflater.unconsumed_tail
            or sha384(raw).digest() != checksum):
        raise LedgerError("compressed certified record differs from its retained bytes")
    return raw


def _stored(root, height):
    target = root / NAME
    if not target.exists():
        return None
    with closing(_db(target)) as db:
        row = db.execute("SELECT chain,parent,tip,digest,bytes,frame FROM seals WHERE height=?", (height,)).fetchone()
    if row is None:
        return None
    chain, parent, tip, checksum, length, frame = row
    raw = decode(frame, length, checksum)
    value = loads(raw)
    _object(value, {"source", "seal"}, "retained certified record")
    body = value["seal"]["native_block"]["body"]
    if (body["height"], body["chain_id"], body["parent_hash"], block_id(body)) != (height, chain, parent, tip):
        raise LedgerError("record differs from its certified storage index")
    return value


def read(root, height, *, expected_compressed=None, max_bytes=MAX_BYTES):
    root = Path(root)
    path = root / f"{height:08d}.json"
    compact = _stored(root, height)
    if compact is not None:
        if path.exists() or expected_compressed is False:
            raise LedgerError("certified record conflicts with its storage era")
        return compact, True
    if expected_compressed:
        raise LedgerError("missing certified record in the admitted storage backend")
    return read_json(path, max_bytes=max_bytes), False
