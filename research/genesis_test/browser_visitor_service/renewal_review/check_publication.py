"""Offline regression for native H5 proof renewal. Only disposable TEST identities."""
import ast
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import time


def need(ok, label):
    if not ok:
        raise AssertionError(label)


def refused(label, call, *, reason=None):
    try:
        call()
    except ValueError as error:
        if reason is not None:
            need(str(error) == reason, f"{label} failed for an unrelated reason")
        return
    raise AssertionError(f"{label} was accepted")


def corrupt(signatures):
    suite = next(iter(signatures))
    value = signatures[suite]
    signatures[suite] = ("A" if value[0] != "A" else "B") + value[1:]


def check_restore_floor(f, lab, old, new, sources):
    # Run the measured function without importing device or mount adapters.
    # Keep the candidate's policy checks in a private namespace. Only the
    # identity commitments are replaced with those of the disposable H5.
    namespace = {"history": f.history}
    policy = "community_h5_policy.py"
    exec(compile(sources[policy], policy, "exec"), namespace)
    head, profile = lab.head, lab._profile
    pin = namespace["pin"]
    namespace.update(CHAIN=pin(head.chain_id), TIP=pin(head.tip),
                     ROOT=pin(head.state_commitment()), WITNESS=pin(profile["pin"]),
                     SPONSOR=pin(head.state["accounts"]["sponsor"]["policy"]))
    seat = "community_public_seat.py"
    tree = ast.parse(sources[seat], filename=seat)
    floor, = [node for node in tree.body
              if isinstance(node, ast.FunctionDef) and node.name == "verify_floor"]
    exec(compile(ast.Module(body=[floor], type_ignores=[]), seat, "exec"), namespace)

    issued, expiry = new["statement"]["issued_at"], new["statement"]["valid_until"]

    def verify(retained=old, renewed=new, now=issued, stop=expiry - 1):
        return namespace["verify_floor"](head, retained, renewed, profile, f.c, now, stop)

    anchor, keys = verify()
    need(anchor == f.history.retained_anchor(new["statement"]) and "valid_until" not in anchor,
         "restore must return the native anchor without expiry")
    need(keys == f.history.validate_policy(profile["policy"], profile["pin"], f.c),
         "restore witness keys")
    refused("unchanged issuance", lambda: verify(retained=new))
    refused("stop at expiry", lambda: verify(stop=expiry))
    refused("stop after expiry", lambda: verify(stop=expiry + 1))
    refused("stop reached", lambda: verify(stop=issued))
    refused("expired checkpoint", lambda: verify(now=expiry, stop=expiry + 1),
            reason="checkpoint is expired or issued in the future")
    for field, cp in (("retained", old), ("renewed", new)):
        bad = deepcopy(cp)
        corrupt(next(iter(bad["approvals"].values())))
        refused(f"restore {field} witness", lambda: verify(**{field: bad}),
                reason="checkpoint witness signature verification failed")
    altered = deepcopy(new)
    altered["statement"]["valid_until"] += 1
    refused("unsigned extension of expiry", lambda: verify(renewed=altered, stop=expiry),
            reason="checkpoint witness signature verification failed")
    print("PASS native H5 restore floor, anchor without expiry, signed expiry and STOP bounds,"
          " invalid retained and renewed witnesses refused", flush=True)


def check_renewal(f, pub, lab, sources):
    port = f.port
    before = lab.history()["payload"]
    start = lab.reader_pins()
    initial = port.Reader(port.decode_parts(before), start)
    ids = initial.rows[-1]["ids"]
    old = port.loads(before["checkpoints"][-1])
    raw = before["receipts"][-1].encode()
    block = port.loads(before["seals"][-1], max_bytes=lab.head.round_envelope_budget)["native_block"]
    initial_proof = port.payment_receipt(before, start, ids[0])

    pins = lab.renew()
    expected = lab.history()["payload"]
    new = port.loads(expected["checkpoints"][-1])
    now = int(time.time())
    need(pins["head"] != start["head"] and pins["tip"] == start["tip"] and
         new["statement"]["issued_at"] > old["statement"]["issued_at"], "same-tip renewal")
    check_restore_floor(f, lab, old, new, sources)
    # This is the original publication failure. The checkpoint changes but
    # the stored settlement still embeds the previous checkpoint.
    stale = dict(before, checkpoints=[*before["checkpoints"][:-1], f.wire(new)])
    refused("stale H5 receipt", lambda: port.Reader(port.decode_parts(stale), pins),
            reason="Receipt differs from the native settlement proof")

    def renew(**changes):
        args = dict(head=lab.head, old=old, new=new, block=block, ids=ids,
                    original_raw=raw, now=now, profile=lab._profile)
        return pub.renewed_receipts(**{**args, **changes})

    bad_receipts = port.loads(raw)
    bad_receipts[0]["packet"]["id"] = "0" * 64
    refused("altered old packet", lambda: renew(original_raw=pub.encode(bad_receipts)))
    refused("old packet missing", lambda: renew(original_raw=b"[]"))
    refused("wrong H5 IDs", lambda: renew(ids=initial.rows[-2]["ids"]))
    refused("old checkpoint replay", lambda: renew(new=old))
    refused("expired renewal", lambda: renew(now=new["statement"]["valid_until"] + 1))
    wrong = deepcopy(new)
    wrong["statement"]["block_id"] = initial.rows[-2]["receipt"]["block_hash"]
    refused("different tip", lambda: renew(new=wrong))
    bad_block = deepcopy(block)
    corrupt(next(iter(bad_block["certificate"].values())))
    refused("changed block certificate", lambda: renew(block=bad_block))
    for field, checkpoint in (("old", old), ("new", new)):
        bad = deepcopy(checkpoint)
        corrupt(next(iter(bad["approvals"].values())))
        refused(f"{field} witness signature", lambda: renew(**{field: bad}))

    fresh = pub.encode(renew())
    need(fresh != raw, "settlement was not renewed")
    rebuilt = dict(stale, receipts=[*before["receipts"][:-1], fresh.decode()])
    need(rebuilt == expected, "publication differs from independently generated native history")
    reader = port.Reader(port.decode_parts(rebuilt), pins)
    proof = port.payment_receipt(rebuilt, pins, ids[0])
    need(proof["settlement"] != initial_proof["settlement"] and
         proof == dict(initial_proof, settlement=reader.rows[-1]["settlements"][0]),
         "renewal must preserve the payment and refresh its witness proof")
    need(initial.rows[:-1] == reader.rows[:-1] and
         initial.rows[-1] == dict(reader.rows[-1], settlements=initial.rows[-1]["settlements"]),
         "renewal changed certified history")
    print("PASS stale H5 receipt reproduced, damaged inputs refused, renewed native proof replayed",
          flush=True)
    return pins, proof


def check_journey(f, lab, pins, original):
    port = f.port
    keys = f.fresh()
    policy = port.policy(keys)
    visitor = f.name(policy)
    body = lab._registration(policy, 25)
    request = dict(body=body, proof=f.wallet.sign_message(f.c, keys, f.ledger.proof_message(body)))
    invalid = deepcopy(request)
    corrupt(invalid["proof"])
    refused("invalid possession proof", lambda: lab.grant(invalid))
    grant = lab.grant(request)
    refused("second grant", lambda: lab.grant(request))
    # Test native nonce enforcement separately from the fixture's one-shot guard.
    accepted = lab._work.seals[-1]["native_block"]["body"]["transactions"][0]
    refused("replayed signed registration", lambda: lab.head.prepare_block([accepted]))

    body = lab.head.transaction("transfer", visitor, dict(to=lab.recipient, fee=9, amount=7))
    payment = f.signed(keys, body)
    invalid = deepcopy(payment)
    corrupt(invalid["signatures"])
    refused("invalid payment signature", lambda: lab.pay(f.wire(invalid)))
    txid = lab.pay(f.wire(payment))
    refused("second send", lambda: lab.pay(f.wire(payment)))
    refused("replayed signed payment", lambda: lab.head.prepare_block([payment]))

    payload = lab.history()["payload"]
    reader = port.Reader(port.decode_parts(payload), lab.reader_pins())
    rows = reader.rows
    need(len(rows) == 7 and all(sum(a[0] for a in r["accounts"].values()) == 10000
                                for r in rows), "height or supply")
    need(all(len(r["certificate"]) >= 3 and len(r["validators"]) == 4 for r in rows),
         "native certification")
    r5, r6, r7 = rows[-3:]
    need(r6["ids"] == [grant] and r6["fees"] == 14 and r6["accounts"] ==
         {**r5["accounts"], "sponsor": [9532, 3], visitor: [25, 0], "fees": [69, 0]},
         "one 25 TEST grant and 14 TEST registration fee")
    need(r7["ids"] == [txid] and r7["fees"] == 9 and r7["accounts"] ==
         {**r6["accounts"], visitor: [9, 1], lab.recipient: [114, 0], "fees": [78, 0]},
         "one 7 TEST transfer and 9 TEST transfer fee")
    need(port.payment_receipt(payload, pins, original["id"]) == original,
         "H5 payment no longer independently verifiable at H7")
    need(port.payment_receipt(payload, pins, txid) == dict(
        id=txid, height=7, tip=r7["receipt"]["block_hash"], settlement=r7["settlements"][0],
        amount=7, fee=9, to=lab.recipient, sender=visitor, signed=len(r7["certificate"])),
        "native H7 payment proof")
    print("PASS disposable H6 grant 25+14, H7 payment 7+9, duplicate and signature refusals,"
          " H5 and H7 receipt replay, 10000 TEST conserved")


def main(build, site):
    sys.dont_write_bytecode = True
    os.environ["FIXTURE_RUNTIME"] = str(site / "runtime")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lab_ledger as f
    from check_build import EXPECTED
    from build_candidate import names, read

    overlay = build / "overlay"
    manifest = json.loads(read(build / "candidate.json", EXPECTED))
    need(manifest["live"] is False and manifest["signing"] is False and
         names(overlay) == set(manifest["files"]), "inactive build scope")
    sources = {}
    for name, digest in manifest["files"].items():
        data = read(overlay / name, digest)
        if name in ("community_public_seat.py", "community_h5_policy.py"):
            sources[name] = data
    sys.path.insert(0, str(overlay))
    import community_publication as pub
    need(Path(pub.__file__) == overlay / "community_publication.py", "wrong publication source")
    lab = f.Lab()
    pins, original = check_renewal(f, pub, lab, sources)
    check_journey(f, lab, pins, original)


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 3:
        raise SystemExit("usage: check_publication.py BUILD SITE")
    main(*(Path(p).resolve(strict=True) for p in sys.argv[1:]))
