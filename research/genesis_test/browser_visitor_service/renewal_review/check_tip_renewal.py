"""Repeated disposable current-tip refresh, native replay and refusal cases."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time


def refused(reason, fn):
    try:
        fn()
    except ValueError as exc:
        if reason not in str(exc):
            raise AssertionError(f"unrelated refusal, expected {reason!r}") from exc
        return
    raise AssertionError(f"missing refusal {reason!r}")


def check(build, site):
    os.environ["FIXTURE_RUNTIME"] = str(site / "runtime")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lab_ledger as f
    from build_candidate import names, read
    from check_build import EXPECTED
    from feed_lab import Channel
    from tip_renewal import need, renew_fixture, verify_extension

    overlay = build / "overlay"
    manifest = json.loads(read(build / "candidate.json", EXPECTED))
    need(manifest["live"] is False and manifest["signing"] is False and
         names(overlay) == set(manifest["files"]), "inactive build")
    for name, digest in manifest["files"].items():
        read(overlay / name, digest)
    sys.path.insert(0, str(overlay))
    import community_publication as pub
    need(Path(pub.__file__) == overlay / "community_publication.py", "publication source")

    lab = f.Lab()
    with tempfile.TemporaryDirectory() as temp:
        channel = Channel(pub, lab, lab.payload(), Path(temp))
        lab.renew()
        channel.publish()
        floor = dict(lab.floor)
        refused("fixture status", lambda: renew_fixture(lab, channel))
        visitor = f.fresh()
        body = lab._registration(f.port.policy(visitor), 25)
        proof = f.wallet.sign_message(f.c, visitor, f.ledger.proof_message(body))
        grant = channel.post("grant", f.wire(dict(body=body, proof=proof)))
        for height in (6, 7):
            if height == 7:
                tx = lab.head.transaction("transfer", lab.visitor, dict(to=lab.recipient, fee=9, amount=7))
                payment = channel.post("pay", f.wire(f.signed(visitor, tx)))
            expected = grant if height == 6 else payment
            payload, pins = lab.payload(), lab.reader_pins()
            original_cp = lab._checkpoints[-1]
            parent = pub.parse(channel.publisher.objects[channel.publisher.entry["cid"]])["previous"]
            first = renew_fixture(lab, channel, exercise=True)
            cp = lab._checkpoints[-1]
            second = renew_fixture(lab, channel)
            need(first["new"] == second["old"] and first["digest"] == second["prior_digest"] and
                 first["txid"] == second["txid"] == expected and
                 len({first["prior_digest"], first["digest"], second["digest"]}) == 3 and
                 pub.parse(channel.publisher.objects[second["new"]])["previous"] == parent,
                 "renewal lineage")
            need(lab.floor == floor and channel.fetch()["seals"] == payload["seals"] and
                 lab.payload()["receipts"][:-1] == payload["receipts"][:-1], "ancestor continuity")

            # Confirm that genuine but regressive signed statements are refused.
            def signed(**changes):
                statement = dict(cp["statement"], **changes)
                fragments = [f.history._sign(n, k, statement, lab._profile["policy"], f.c)
                             for n, k in list(lab._witnesses.items())[:2]]
                bundle = f.history.assemble(fragments)
                f.history.authenticate(lab._profile["policy"], floor["pin"], bundle,
                                       at_unix=statement["issued_at"], backend=f.c)
                return bundle

            options = dict(floor=floor, current=pins, now=int(time.time()), stop=channel.window.stop)
            def evaluate(bundle=cp, **overrides):
                return verify_extension(payload, bundle, **{**options, **overrides})

            old = original_cp["statement"]
            refused("STOP", lambda: evaluate(stop=options["now"]))
            refused("extend beyond STOP", lambda: evaluate(stop=cp["statement"]["valid_until"]))
            refused("discontinuous issuance", lambda: evaluate(original_cp))
            refused("discontinuous issuance", lambda: evaluate(signed(issued_at=old["issued_at"] - 1)))
            refused("extend beyond STOP", lambda: evaluate(signed(valid_until=old["valid_until"] - 1)))
            refused("conflicts", lambda: evaluate(signed(state_root=lab._checkpoints[4]["statement"]["state_root"])))
            refused("changed H5 floor", lambda: evaluate(floor=dict(floor, head=pins["head"])))
            refused("Wrong checkpoint", lambda: evaluate(current=lab.reader_pins()))
            refused("witness scope", lambda: evaluate(dict(cp, approvals=dict(list(cp["approvals"].items())[:1]))))
            refused("signature verification failed", lambda: evaluate(
                dict(cp, statement=dict(cp["statement"], valid_until=cp["statement"]["valid_until"] + 1))))
            need(channel.fetch() == lab.payload() and channel.publisher.entry["cid"] == second["new"],
                 "refusal changed publication")
            print(f"PASS H{height} two signed extensions, three distinct settlement digests, "
                  "same transaction and ancestors, ten negative checks", flush=True)

        current = f.port.Reader(f.port.decode_parts(channel.fetch()), lab.reader_pins())
        need(current.rows[-2]["ids"] == [grant] and current.rows[-1]["ids"] == [payment] and
             current.rows[-1]["accounts"][lab.visitor] == [9, 1] and
             lab.payment(payment)["settlement"] == second["digest"], "final payment")
        channel.close()
        refused("fixture status", lambda: renew_fixture(lab, channel))
        print("PASS H5 startup unchanged, H6/H7 replay, one grant, one payment, 10000 TEST, STOP")


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 3:
        raise SystemExit("usage: check_tip_renewal.py BUILD SITE")
    check(*(Path(p).resolve(strict=True) for p in sys.argv[1:]))
