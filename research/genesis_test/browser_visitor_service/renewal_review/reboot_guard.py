"""Post-reboot custody preflight. No write, key access or authority to sign."""
import os
import sqlite3
import stat
from contextlib import closing
from hashlib import sha256
from retained_reconciliation import START, STOP, SCOPE, need, pin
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
    return result


def empty_grant_state(root):
    for name, tables in (("public.sqlite", ("journal", "grant_nonce")),
                         ("public-00001.sqlite", ("reservations",))):
        with closing(sqlite3.connect((root/name).as_uri()+"?mode=ro", uri=True, timeout=1)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            need(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
            for table in tables:
                need(db.execute("SELECT type FROM sqlite_master WHERE name=?", (table,)).fetchall() == [("table",)])
                need(db.execute("SELECT 1 FROM "+table+" LIMIT 1").fetchone() is None)


def inspect_locked(root, descriptor, scope, clock):
    """Run under the existing exclusive journal lock after historical authentication."""
    import json
    before = snapshot(root)
    need(pin(descriptor) == DEPLOYMENT)
    claimed = []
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
    empty_grant_state(root)
    result = audit_schedule(descriptor, DEPLOYMENT, scope, claimed, int(clock()))
    need(result["stop"] == STOP and snapshot(root) == before)
    return result
