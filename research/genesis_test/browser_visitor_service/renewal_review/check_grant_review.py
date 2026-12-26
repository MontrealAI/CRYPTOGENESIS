"""Disposable SQLite and public-history reconciliation. No operator inputs."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent


def need(ok, reason):
    if not ok:
        raise AssertionError(reason)


def projection(root):
    # Only called on the test's private temporary directory while writers
    # are closed. No database paths or raw intents leave this fixture.
    def read(name, tables):
        path = root / name
        need(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1, "database")
        need(not any(root.glob(name+"-*")), "sidecar")
        db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=0)
        try:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            need(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity")
            need(set(db.execute("SELECT name FROM sqlite_master WHERE type='table'")) ==
                 {(t,) for t in tables}, "table inventory")
            return {table: sorted([sha256(v).hexdigest() if type(v) is bytes else v for v in row]
                                  for row in db.execute("SELECT * FROM "+table))
                    for table in tables}
        finally:
            db.close()
    db = read("public.sqlite", ("public_scope", "starter_tranche", "grant_nonce", "journal"))
    db.update(read("public-00001.sqlite", ("reservations",)))
    claims = sorted([p.name, sha256(p.read_bytes()).hexdigest()] for p in root.glob("*.claim"))
    return dict(schema="light-test-grant-projection/1", claims=claims, **db)


def exercise(f, root, extend):
    from community_grant_gate import GrantGate
    import community_h5_policy as policy
    import community_window as window
    from public_visitor_admission import CommunityH5Admission
    import grant_review as review

    lab = f.Lab()
    lab.renew()
    floor = lab.reader_pins()
    state = lab.head.state_commitment()
    sponsor = f.port.digest(lab.head.state["accounts"]["sponsor"]["policy"])
    with patch.multiple(policy, CHAIN=policy.pin(lab.chain), TIP=policy.pin(lab.head.tip),
                        ROOT=policy.pin(state), SPONSOR=sponsor, WITNESS=policy.pin(floor["pin"])):
        scope = policy.scope_for(lab.chain, lab.head.tip, floor["pin"])
        scope_pin = f.port.digest(scope)
        visitor = f.fresh()
        wallet = f.port.policy(visitor)
        body = lab._registration(wallet, 25)
        proof = f.wallet.sign_message(f.c, visitor, f.ledger.proof_message(body))
        request = f.canonical(dict(body=body, proof=proof))
        gate = GrantGate(root, initialize=True)
        claim = window.durable_claims(root)
        seen = []
        retained = []
        with patch.object(window, "SCOPE", scope_pin):
            first = f.port.digest({"test": "previous H5 window"})
            claim("window", first, scope_pin)
            claim("renew", first, f.port.digest(lab._checkpoints[-1]["statement"]))

        def extend_head():
            from tip_renewal import verify_extension
            h = lab.head.height
            prior = lab._checkpoints[-1]
            previous = prior["statement"]["issued_at"]
            deadline = time.monotonic()+3
            while int(time.time())<=previous:
                need(time.monotonic()<deadline, "clock stalled")
                time.sleep(.05)
            cp = lab._checkpoint()
            now = int(time.time())
            result,report = verify_extension(lab.payload(),cp, floor=floor,
                current=lab.reader_pins(),now=now,stop=now+600)
            run = f.port.digest({"fixture":h,"index":len(retained)})
            retained.append((h,run,f.canonical(prior)))
            claim("window",run,scope_pin)
            claim("renew",run,f.port.digest(cp["statement"]))
            lab._checkpoints[-1]=cp
            lab._receipts[-1]=f.port.loads(result["receipts"][-1])
            need(lab.payload()==result and report["txid"]==seen[-1],"lease changed transaction")


        def verified(head, wire):
            need(wire == request and head is lab.head, "request")
            head._authorize(wallet, proof, f.ledger.proof_message(body),
                            head.state["retired_families"], all_keys=True)
            return True

        def sponsor_sign(message):
            need(message == f.ledger.tx_message(body), "scope")
            gate.reserve(lab.head, request, verified)
            claim("sponsor", str(body["nonce"]), f.port.digest(body))
            return f.wallet.sign_message(f.c, lab._sponsor, message)

        def include(wire):
            seen.append(lab._include(f.port.loads(wire)))
            claim("block", str(lab.head.height), f.port.digest(lab._checkpoints[-1]["statement"]))

        api = CommunityH5Admission(root / "public.sqlite", scope=scope, expected_scope_sha256=scope_pin,
            verified_view=lambda: lab.head, tip_at=lambda n: lab._checkpoints[n-1]["statement"]["block_id"],
            enqueue_once=include, sign_sponsor=sponsor_sign,
            read_history=lambda: dict(policy=lab._profile["policy"], seals=lab._work.seals,
                                      checkpoints=lab._checkpoints))

        earlier = f.canonical(projection(root)["claims"])

        def freeze():
            p = lab.payload()
            return (p["profile"].encode(), *(tuple(s.encode() for s in p[k])
                    for k in ("seals", "receipts", "checkpoints")))

        def pins(snapshot):
            return dict(lab.reader_pins(), state=lab.head.state_commitment(), floor=floor["tip"],
                        floor_state=state, floor_head=floor["head"], sponsor=sponsor,
                        policy=f.port.digest(wallet), request=review.sha(request), snapshot=review.sha(snapshot),
                        earlier=review.sha(earlier))

        hold = dict(status="hold", retry=False, live=False)
        rejected = []

        def refuse(label, blocks, masked, anchor):
            need(review.review(f.port, blocks, masked, f.canonical(anchor), earlier=earlier,
                               retained=tuple(retained)) == hold, label)
            rejected.append(label)

        initial = f.canonical(projection(root))
        refuse("empty records", freeze(), initial, pins(initial))
        with patch.object(window, "SCOPE", scope_pin):
            grant = api.grant(request)
            if extend:
                extend_head()
                extend_head()
            earlier_six = tuple(retained)
            six = freeze()
            six_masked = f.canonical(projection(root))
            six_anchor = pins(six_masked)
            payment = lab.head.transaction("transfer", f.name(wallet), dict(to=lab.recipient, amount=7, fee=9))
            paid = api.payment(f.canonical(f.signed(visitor, payment)))
            if extend:
                extend_head()
                extend_head()
        need(seen == [grant, paid], "operation count")
        snapshot = projection(root)
        masked = f.canonical(snapshot)
        anchor = pins(masked)
        blocks = freeze()
        expected = dict(status="disposable-match", retry=False, live=False,
            receipt=dict(height=6, id=grant, settlement=f.port.digest(lab._receipts[5][0]),
                         amount=25, fee=14, nonce=2))
        need(review.review(f.port, six, six_masked, f.canonical(six_anchor), earlier=earlier, retained=earlier_six) == expected, "H6 receipt")
        need(review.review(f.port, blocks, masked, f.canonical(anchor), earlier=earlier, retained=tuple(retained)) == expected, "H7 receipt")
        print("PASS disposable H6 grant after H7 payment, post-H5 renewals",len(retained),flush=True)
        if extend:
            def bad(records, label):
                need(review.review(f.port,blocks,masked,f.canonical(anchor),earlier=earlier,
                                   retained=tuple(records))==hold,label)
                rejected.append(label)
            bad([], "missing original proofs")
            bad(retained[1:], "missing first window")
            bad(retained[:-1], "missing last window")
            bad(retained[::-1], "reversed windows")
            bad([retained[0],*retained], "duplicate window")
            h,run,raw=retained[0]
            altered=json.loads(raw)
            votes=next(iter(altered["approvals"].values()))
            k=next(iter(votes))
            votes[k]=("A" if votes[k][0]!="A" else "B")+votes[k][1:]
            bad([(h,run,f.canonical(altered)),*retained[1:]],"changed original witness")
            bad([(h,"f"*64,raw),*retained[1:]],"unbound window")
            bad([(h+1,run,raw),*retained[1:]],"wrong height")
            for seed in ([], snapshot["claims"]):
                forged=f.canonical(seed)
                need(review.review(f.port,blocks,masked,f.canonical(dict(anchor,earlier=review.sha(forged))),
                     earlier=forged,retained=tuple(retained))==hold,"baseline drift")
                rejected.append("baseline drift")
        for key in ("policy", "request", "head", "floor", "floor_state", "floor_head", "sponsor",
                    "snapshot", "state", "pin", "chain", "tip"):
            refuse("wrong "+key, blocks, masked, dict(anchor, **{key:"0"*64}))
        refuse("missing receipts", (*blocks[:2], blocks[2][:-1], blocks[3]), masked, anchor)
        refuse("rollback", six, six_masked, anchor)
        refuse("pending payment", six, masked, dict(six_anchor, snapshot=review.sha(masked)))
        refuse("malformed journal", blocks, masked+b" ", dict(anchor, snapshot=review.sha(masked+b" ")))
        bad_proofs = json.loads(blocks[2][5])
        bad_proofs[0]["packet"]["id"] = "0"*64
        changed = (*blocks[:2], (*blocks[2][:5], f.canonical(bad_proofs), blocks[2][6]), blocks[3])
        refuse("changed settlement", changed, masked, anchor)
        expires = lab._checkpoints[-1]["statement"]["valid_until"]
        with patch.object(review, "time", side_effect=(expires-1, expires)):
            refuse("expired during replay", blocks, masked, anchor)
        with patch.object(review, "time", return_value=expires):
            refuse("expired", blocks, masked, anchor)
        for key, i, col in (("public_scope",0,1), ("starter_tranche",0,1), ("grant_nonce",0,3),
                            ("journal",0,2), ("journal",0,4), ("journal",1,3),
                            ("claims",-1,1), ("claims",0,1), ("reservations",0,1),
                            ("reservations",0,2)):
            bad = json.loads(masked)
            bad[key][i][col] = "0"*64
            raw = f.canonical(bad)
            refuse(f"swapped {key}/{col}", blocks, raw, dict(anchor, snapshot=review.sha(raw)))
        for accepted in (0, True, expires):
            bad = json.loads(masked)
            bad["reservations"][0][3] = accepted
            raw = f.canonical(bad)
            refuse("invalid reservation time", blocks, raw, dict(anchor, snapshot=review.sha(raw)))
        for duplicate in (False, True):
            bad = json.loads(masked)
            if duplicate:
                bad["reservations"].append(bad["reservations"][0])
            else:
                bad["grant_nonce"].clear()
            raw = f.canonical(bad)
            refuse("extra" if duplicate else "missing", blocks, raw, dict(anchor,snapshot=review.sha(raw)))
        need(snapshot == projection(root) and seen == [grant, paid], "reconciliation changed records")
        print(f"PASS {len(rejected)} held cases, original disposable records unchanged, no retry")


def main(build, site):
    os.environ["FIXTURE_RUNTIME"] = str(site / "runtime")
    sys.path.insert(0, str(HERE))
    import lab_ledger as f
    from check_build import EXPECTED
    from build_candidate import names, read
    overlay = build / "overlay"
    manifest = json.loads(read(build / "candidate.json", EXPECTED))
    need(manifest["signing"] is False and manifest["live"] is False and
         names(overlay) == set(manifest["files"]), "inactive manifest")
    for name, digest in manifest["files"].items():
        read(overlay / name, digest)
    sys.path.insert(0, str(overlay))
    for extend in (False,True):
        with tempfile.TemporaryDirectory() as temp:
            exercise(f, Path(temp), extend)


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 3:
        raise SystemExit("usage: check_grant_review.py BUILD SITE")
    main(*(Path(x).resolve(strict=True) for x in sys.argv[1:]))
