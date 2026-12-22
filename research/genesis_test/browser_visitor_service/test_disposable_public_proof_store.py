"""Exercise a fresh process restart with certified disposable public bytes only."""
import subprocess
import tempfile
from contextlib import closing
import sqlite3
import json

# Shared disposable certified history builder and baseline assertions.
from test_disposable_public_snapshot import (captures, crypto, digest, fixture, history, keys, loads, os, Path,
    producer, refused, rows, scope, submission, sys, web, witnesses, wpolicy)
from public_visitor_application import raw_cid
from public_visitor_proof_store import PublicVisitorProofStore

pin_scope = digest(scope)
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    path = d / "public.sqlite"
    def reopen():
        return PublicVisitorProofStore(path, producer=producer, expected_scope_sha256=pin_scope, enabled=True)
    refused(lambda: PublicVisitorProofStore(path, producer=producer, expected_scope_sha256=pin_scope))
    store = reopen()
    refused(store)
    store.publish_current()
    old_feed, old_objects = store()
    old_tip, = loads(old_feed)["entries"]
    old_cid = old_tip["cid"]
    old_cp, _ = rows[-1]
    stamp = old_cp["statement"]["issued_at"]
    import time as wall
    while int(wall.time()) <= stamp:
        wall.sleep(0.1)
    now = int(wall.time())
    statement = dict(old_cp["statement"], issued_at=now, valid_until=now+3600)
    cp = history.assemble([history._sign(w, keys[w], statement, wpolicy, crypto) for w in witnesses[:2]])
    head = fixture.ledger
    block = fixture.seals[-1]["native_block"]
    body = block["body"]
    receipts = [dict(certificate=block["certificate"],
        packet=submission.browser_settlement(head, cp, lambda h: body,
            submission.transaction_id(item), head.height, at_unix=now)) for item in body["transactions"]]
    rows[-1] = cp, receipts
    # Deterministic mid-transaction interruption: prior pointer survives and
    # the newly inserted generation, membership and blobs are rolled back.
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TRIGGER break_publication BEFORE UPDATE ON current
                    BEGIN SELECT RAISE(ABORT,'simulated failed publication'); END""")
    try:
        store.publish_current()
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("publication did not interrupt")
    assert store()[0] == old_feed
    with closing(sqlite3.connect(path)) as db, db:
        assert db.execute("SELECT count(*) FROM generations").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM objects").fetchone() == (len(old_objects),)
        db.execute("DROP TRIGGER break_publication")
    store.publish_current()
    fresh_feed, fresh_objects = store()
    fresh_tip, = loads(fresh_feed)["entries"]
    assert fresh_tip == dict(old_tip, cid=fresh_tip["cid"]) and fresh_tip["cid"] != old_cid
    assert old_cid not in fresh_objects and store.resolve_verified_cid(old_cid) == old_objects[old_cid]
    # Separate Python OS process receives only the public observer capture and pins.
    observed = captures()
    capture_file = d / "public-capture.json"
    capture_file.write_text(json.dumps(dict(scope=scope,
        profile=observed["profile"].decode(), seals=[b.decode() for b in observed["seals"]],
        receipts=[b.decode() for b in observed["receipts"]], checkpoints=[b.decode() for b in observed["checkpoints"]])))
    code = """
from pathlib import Path
import sys
import json
from public_visitor_admission import digest
from public_visitor_application import raw_cid
from public_visitor_proof_store import PublicVisitorProofStore
from public_visitor_snapshot import PublicVisitorSnapshot
d=json.loads(Path(sys.argv[1]).read_text())
scope=d.pop('scope')
capture={k:v.encode() if k=='profile' else tuple(x.encode() for x in v) for k,v in d.items()}
p=PublicVisitorSnapshot(scope=scope,expected_scope_sha256=digest(scope),stock_reader=sys.argv[2],
                        read_certified=lambda:capture,enabled=True)
s=PublicVisitorProofStore(sys.argv[3],producer=p,expected_scope_sha256=digest(scope),enabled=True)
try: s.resolve_verified_cid(sys.argv[4])
except ValueError: pass
else: raise AssertionError('cold read without independently verified fresh source')
s.publish_current()
assert raw_cid(s.resolve_verified_cid(sys.argv[4]))==sys.argv[4]
print('PASS separate fresh process can reverify the superseded CID from durable public proof bytes')
"""
    subprocess.run([sys.executable, "-c", code, str(capture_file), str(web/"port.py"), str(path),old_cid],
                   check=True, env=dict(os.environ, PYTHONPATH=str(Path(__file__).parent)+":"+os.environ["PYTHONPATH"]))
    with closing(sqlite3.connect(path)) as db:
        with db:
            db.execute("UPDATE current SET generation=?", (old_cid,))
        refused(store)
        with db:
            db.execute("UPDATE current SET generation=?", (fresh_tip["cid"],))
            db.execute("UPDATE objects SET payload=? WHERE cid=?", (b"tampered",old_cid))
        refused(lambda: store.resolve_verified_cid(old_cid))
        with db:
            db.execute("DELETE FROM objects WHERE cid=?", (old_cid,))
        refused(lambda: store.resolve_verified_cid(old_cid))
        foreign = b"PRIVATE-ONLY-SENTINEL"
        fake = raw_cid(foreign)
        with db:
            db.execute("INSERT INTO objects VALUES (?,?)", (fake,foreign))
            db.execute("INSERT INTO members VALUES (?,?)", (fresh_tip["cid"],fake))
        refused(lambda: store.resolve_verified_cid(fake))
        with db:
            db.execute("UPDATE scope SET pin='other'")
        refused(reopen)
    print("PASS atomic public proof store; altered pointer, changed/missing old bytes, fabricated membership and foreign scope refused")
