"""Synthetic H5 only. No original directory, operator data or network input."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def check(ok):
    if not ok:
        raise ValueError("H5 hold")


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# The original module is a fragment normally composed into the owner window.
fragment = runpy.run_path(str(Path(__file__).with_name("match.py")),
                       init_globals=dict(check=check, digest=digest, os=os))
match = fragment["match_certified_journals"]
quiet = fragment["quiet_owner_databases"]
NAMES = ("public.sqlite", "public-00001.sqlite")
SCOPE = dict(chain="test", floor_height=5, floor_tip="H5", ttl_blocks=12,
             tranche=dict(first_nonce=2, max_grants=100, sponsor="sponsor", amount=25, fee=14))
HEAD = SimpleNamespace(chain_id="test", height=5, tip="H5", state_commitment=lambda: "state",
                       state={"accounts": {"sponsor": {"nonce": 2}}})
VERIFIED = dict(seals=[None] * 5, checkpoints=[None] * 4 +
                [dict(statement=dict(block_id="H5", state_root="state"))])


def prepare(root, target, kind):
    for name in NAMES:
        path = root / name
        with closing(sqlite3.connect(path)) as db, db:
            if kind == "wal-mode" and name == target:
                check(db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",))
            if name == NAMES[0]:
                db.executescript("CREATE TABLE public_scope(chain,pin);"
                                 "CREATE TABLE starter_tranche(chain,pin);"
                                 "CREATE TABLE grant_nonce(chain,sponsor,nonce,txid);"
                                 "CREATE TABLE journal(chain,slot,intent,txid,signed);")
                db.execute("INSERT INTO public_scope VALUES('test',?)", (digest(SCOPE),))
                db.execute("INSERT INTO starter_tranche VALUES('test',?)",
                           (digest(dict(chain="test", **SCOPE["tranche"])),))
            else:
                db.execute("CREATE TABLE reservations(nonce,account,request,accepted)")
        path.chmod(0o600)
    check({p.name for p in root.iterdir()} == set(NAMES))
    if kind.startswith("-"):
        (root / (target + kind)).write_bytes(b"retained")
    if kind == "wal-mode":
        check((root / target).read_bytes()[18:20] == b"\x02\x02")


def snapshot(root):
    def info(p):
        st = p.stat()
        return (st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    return info(root), {p.name: (info(p), p.read_bytes()) for p in root.iterdir()}


class JournalReadback(unittest.TestCase):
    def run_case(self, target="", kind="clean"):
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            prepare(root, target, kind)
            before = snapshot(root)
            with patch.object(sqlite3, "connect", wraps=sqlite3.connect) as connect:
                if target:
                    with self.assertRaises(ValueError):
                        quiet(root, first_window=True)
                    with self.assertRaises(ValueError):
                        match(root, SCOPE, HEAD, VERIFIED, set())
                    self.assertEqual(connect.call_count, 0)
                else:
                    match(root, SCOPE, HEAD, VERIFIED, set())
                    self.assertEqual(connect.call_count, 2)
            self.assertEqual(snapshot(root), before)

    def test_missing_databases(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            quiet(root, first_window=True)
            with self.assertRaises(ValueError):
                quiet(root)
            for left in ("window-1.claim", "public.sqlite-shm", "public-00001.sqlite-wal"):
                path = root / left
                path.touch()
                before = snapshot(root)
                with self.assertRaises(ValueError):
                    quiet(root, first_window=True)
                self.assertEqual(snapshot(root), before)
                path.unlink()

    def test_clean_rollback(self):
        self.run_case()

    def test_hold_before_opening_either_database(self):
        for name in NAMES:
            for kind in ("wal-mode", "-journal", "-wal", "-shm"):
                with self.subTest(name=name, kind=kind):
                    self.run_case(name, kind)


if __name__ == "__main__":
    unittest.main(verbosity=2)
