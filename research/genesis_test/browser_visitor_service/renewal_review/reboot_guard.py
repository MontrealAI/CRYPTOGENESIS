"""Post-reboot custody preflight. No write, key access or authority to sign."""
import json
import os
import re
import sqlite3
import stat
from contextlib import closing
from hashlib import sha256
from retained_reconciliation import LAST, START, STOP, SCOPE, need, pin
from schedule_audit import audit_schedule

DEPLOYMENT = "e497afe841a766917bc0fcd34b15902213d2d6cdaea49893c967a6a5ba36de30"
REPORTS = (
    "bdc9f9079df2fadfeb0670456248eb7413ffd4529a287194ba2f10d954a84c7b",
    "a299b251aebb121bf08ae88d80a21213d95ffbcaa6bafc18abaa72bb4443a9e4",
    "0df6f352ce179c982cd98eb98431f420c7da7b0b79c6bdf42249d72e060618e9",
    "356cb8f788d1cd1ed5ac4569b8448e7de2e1ebe0813fb3dadf6f011f1a10167a",
    "55c662a3b34ac52dd82fa13c9a16985a74930702fce1ebd8f30323eb00a3a901",
    "bff273e82ebf460a8ae2a73807a29f8aa57c3c7a1ed544b6d63adef5cb8cf170",
)


def snapshot(root):
    need(root.resolve(strict=True) == root and not os.path.lexists(root.parent / "STOP"))
    s = root.stat()
    need(s.st_uid == os.getuid() and not s.st_mode & 0o077)
    result = {}
    for p in root.iterdir():
        st = p.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.getuid())
        result[p.name] = (st.st_dev, st.st_ino, st.st_size, st.st_ctime_ns)
    need(len(result) == 43)
    # Count alone misses a spent claim replacing a different retained file.
    need(not any(name.startswith(("sponsor-", "block-")) or
                 re.fullmatch(r"public-.*-[0-9]+-advanced[.]json", name)
                 for name in result))
    return result


def empty_grant_state(root, scope):
    """Read the two quiescent owner stores under their existing exclusive lock."""
    need(pin(scope) == SCOPE)
    chain = scope["chain"]
    tranche = pin(dict(chain=chain, **scope["tranche"]))
    fields = {
        "journal": ("chain", "slot", "intent", "txid", "signed"),
        "grant_nonce": ("chain", "sponsor", "nonce", "txid"),
        "reservations": ("nonce", "account", "request", "accepted"),
        "public_scope": ("chain", "pin"),
        "starter_tranche": ("chain", "pin"),
    }
    expected = {"public_scope": [(chain, SCOPE)], "starter_tranche": [(chain, tranche)]}
    for name, tables in (("public.sqlite", ("journal", "grant_nonce", "public_scope", "starter_tranche")),
                         ("public-00001.sqlite", ("reservations",))):
        path = root / name
        st = path.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_uid == os.getuid())
        # A WAL reader can create -shm even in mode=ro. Never replay, strip
        # or ignore sidecars on the original. Hold for a fenced snapshot.
        need(not any(os.path.lexists(root / (name + ext)) for ext in ("-wal", "-shm", "-journal")))
        with path.open("rb") as f:
            header = f.read(20)
        need(header[:16] == b"SQLite format 3\x00" and header[18:20] == b"\x01\x01")
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=1)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("BEGIN")
            need(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
            for table in tables:
                need(db.execute("SELECT type FROM sqlite_master WHERE name=?", (table,)).fetchall() == [("table",)])
                need(tuple(row[1] for row in db.execute("PRAGMA table_info("+table+")")) == fields[table])
                if table in expected:
                    need(db.execute("SELECT chain,pin FROM "+table+" LIMIT 2").fetchall() == expected[table])
                else:
                    need(db.execute("SELECT 1 FROM "+table+" LIMIT 1").fetchone() is None)


def retained_locked(root, descriptor, scope):
    """Historical inputs only, independent of the availability of a live slot."""
    before = snapshot(root)
    need(pin(descriptor) == DEPLOYMENT and pin(scope) == SCOPE)
    claimed, checkpoints = [], []
    for i, digest in enumerate(REPORTS):
        end = START + i*3200 + 3300
        run = pin(["community-00001-local-lease/1", descriptor["protection_pin"], START, i, end])
        raw = (root / ("public-"+run+"-5-renewed.json")).read_bytes()
        need(sha256(raw).hexdigest() == digest)
        doc = json.loads(raw)
        need(doc["report"]["run"] == run and doc["report"]["stop"] == end)
        for kind, ref in (("window", SCOPE), ("renew", pin(doc["checkpoint"]["statement"]))):
            name = kind+"-"+run+".claim"
            need(sha256((root/name).read_bytes()).hexdigest() ==
                 pin(dict(scope=SCOPE, kind=kind, slot=run, ref=ref)))
        claimed.append(run)
        checkpoints.append(doc["checkpoint"])
    need(pin(checkpoints[-1]) == LAST)
    for kind in ("renew", "window"):
        need({name for name in before if name.startswith(kind + "-") and name.endswith(".claim")} ==
             {kind + "-" + run + ".claim" for run in claimed})
    need({name for name in before if name.startswith("public-") and name.endswith("-renewed.json")} ==
         {"public-" + run + "-5-renewed.json" for run in claimed})
    empty_grant_state(root, scope)
    need(snapshot(root) == before)
    return claimed, checkpoints


def inspect_locked(root, descriptor, scope, clock):
    """Run under the existing exclusive journal lock after historical authentication."""
    before = snapshot(root)
    claimed, _ = retained_locked(root, descriptor, scope)
    result = audit_schedule(descriptor, DEPLOYMENT, scope, claimed, int(clock()))
    need(result["stop"] == STOP and snapshot(root) == before)
    return result
