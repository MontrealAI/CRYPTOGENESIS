"""Review-only, signer-free sidecar for the pinned 3346777 TEST checkout.

Run once in a fresh isolated process on the surviving receiving host AFTER
the independent observer stamps the trigger there. No outage controls here.
This reader can return a durable checkpoint. It cannot award live credit.
"""
import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import monotonic_ns

from cryptogenesis import wallet, ledger
from qualification.validation_transcendence import require

sys.path.insert(0, str(Path("scripts/scale_test").resolve(strict=True)))
import cold_rehearsal as cold
import federation_stage as stage
import operator_recovery as op
import rehearsal as r

PINS = Path(__file__).with_name("plan.json")


def replay_reservations(folder, plan):
    """Recheck both authenticated allocations through the last agreed replay."""
    hosts = stage.read(folder/"hosts.json")
    cap = r.cap
    deadline = cap._integer(plan["verification_until_ms"], 1)
    require(len(hosts) == 2 and sorted(h["pool_ids"] for h in hosts) == [[0],[1]]
            and sorted(op.FP(h) for h in hosts) == sorted(plan["verified"]["hosts"]),
            "need both original host reservations")
    for h in hosts:
        require(cap._integer(h["reserved_from_ms"],1) <= plan["valid_from_ms"]
                < plan["expires_ms"] <= deadline <= cap._integer(h["reserved_until_ms"],1),
                "host reservation does not cover setup through replay")
    return hosts


def verify_arm(args, rules):
    plan, profile, checked = stage.admit(args.admission, args.admission_pin)
    require((profile.pools, profile.members) == (2, 49) and
            all(plan[k] == rules["build"][k] for k in ("source", "tree", "wheel_sha256", "provider_sha256")),
            "wrong approved TEST build")
    for name, expected in rules["source_files"].items():
        require(cold.digest(Path(name)) == expected, "harness differs from pinned checkout")
    replay_reservations(args.admission, plan)
    op.verify_install(args.wheel, plan)
    stage.site_preflight.fresh(plan, checked["slots"], op.now())
    packet = stage.pinned(args.arm, args.arm_pin)
    arm, manifest = packet["observed"], packet["manifest"]
    require(manifest["admission_sha256"] == args.admission_pin and manifest["run_id"] == plan["run_id"]
            and len(manifest["pools"]) == 2 and arm["trial"] == args.trial and arm["slot"] == 0
            and arm["attempt_sha256"] == args.attempt and arm["receiver_slot"] == 1
            and arm["plan_sha256"] == cold.digest(PINS) and arm["reader_sha256"] == cold.digest(Path(__file__))
            and arm["route_sha256"] == op.FP(r.route(plan, 0)) and r.route(plan, 0)["to_slot"] == 1,
            "mixed admission, receiver, reader or attempt")
    r.attest(plan, manifest, "site-arm-"+args.trial, arm, packet["approvals"])
    require(len({r.DIGEST(arm[k]) for k in ("attempt_sha256", "survivor_sha256", "failed_provider_sha256",
                                             "outside_clock_sha256", "custody_sha256", "storage_sha256")}) == 6
            and arm["offsite_copy_confirmed"] is True and arm["remote_from_receiver"] is True
            and arm["outside_failed_site"] is True and arm["fresh_caches"] is True
            and r.cap._integer(arm["prepositioned_bytes"]) == 0 and arm["verification_until_ms"] == plan["verification_until_ms"],
            "missing separate route, cold target or custody")
    if args.trial == "route-preflight":
        require([d["chain_id"] for d in manifest["pools"]] ==
                [row["checkpoint"]["chain_id"] for row in rules["retained"]], "wrong preflight domains")
        fixture = rules["retained"][0]
        require(all(arm[k] == fixture[k] for k in ("pin", "checkpoint", "isolated_tip")),
                "preflight must match the original retained control")
    else:
        prior = wallet.read_json(args.route_approval)
        approval = prior["observed"]
        require(op.FP(prior) == arm["route_preflight_sha256"] and approval["decision"] == "PASS"
                and approval["admission"]["admission_sha256"] == args.admission_pin
                and approval["approved_ms"] < arm["armed_ms"]
                and all(approval["admission"][k] == arm[k] for k in
                        ("route_sha256","survivor_sha256","failed_provider_sha256","outside_clock_sha256")),
                "missing matched route preflight")
        r.attest(plan, prior["manifest"], "route-preflight", approval, prior["approvals"])
        require(arm["checkpoint"]["height"] == 415 and arm["checkpoint"]["chain_id"] == manifest["pools"][0]["chain_id"]
                and arm["prefix"]["height"] == 414 and arm["prefix"]["chain_id"] == arm["checkpoint"]["chain_id"]
                and arm["prefix"]["tip"] == arm["isolated_tip"] and r.DIGEST(arm["route_preflight_sha256"])
                and r.DIGEST(arm["admitted_schedule_sha256"]) == op.FP(manifest),
                "wrong live target, preflight or schedule")
    return plan, arm


def isolated_restore(source, dest, arm, mark):
    """All h1..415 seals. No foreign proof is permitted before reconnect."""
    pin, end = arm["pin"], arm["checkpoint"]
    dest.mkdir(mode=0o700)
    local, root = dest/"received.zip", dest/"restored"
    cold.fetch(source, local, pin, mark)
    cold.unpack(local, root, pin)
    mark("restore")
    genesis = wallet.read_json(root/"genesis.json")
    crypto = ledger.OpenSSLCrypto()
    base = cold.c.StandardNativeLedger(genesis, crypto)
    require(base.committee_test and cold.fed.slot(base) == 0 and base.chain_id == end["chain_id"]
            and sorted(p.name for p in (root/"seals").iterdir()) == [f"{n:08d}" for n in range(1,416)]
            and sorted(p.name for p in (root/"verified-feed").iterdir()) == ["genesis-0.json","genesis-1.json"],
            "unexpected public history during isolation")
    feed = cold.FederationHistoryFeed(root/"verified-feed", base, receipt_budget=1024)
    feed.catch_up()
    require(not feed.blocked and feed.position == 0, "foreign proof arrived early")
    prefix = cold.verify_prefix(root, base, 414)
    require(cold.c.checkpoint(prefix) == arm["prefix"], "wrong certified parent")
    feed.history.bind(prefix)
    mark("proof_verification")
    kwargs = dict(crypto=crypto, certified_base=prefix, federation_history=feed.history)
    db = dest/"native"
    with closing(cold.StandardNativeStore(db, genesis, **kwargs)) as store:
        require(cold.c.checkpoint(store.ledger) == arm["prefix"], "wrong store base")
        mark("store_open")
        final = cold.advance(root, prefix, 415, store)
        require(cold.c.checkpoint(final) == cold.c.checkpoint(store.ledger) == end, "wrong certified cut")
        mark("catch_up")
    with closing(cold.StandardNativeStore(db, genesis, **kwargs)) as store:
        require(cold.c.checkpoint(store.ledger) == end, "reopen mismatch")
    outcome = dict(checkpoint=end, prefix=arm["prefix"], native_signer=False, feed_records=0,
                   archive_sha256=pin["archive_sha256"], attempt_sha256=arm["attempt_sha256"])
    wallet.write_json(dest/"outcome.json", outcome)
    require(wallet.read_json(dest/"outcome.json") == outcome, "outcome mismatch")
    mark("durable_readback")


def measure(args, rules, target):
    # No waiting for a fresh stamp after launch. The observer must have
    # confirmed the event before this interpreter was dispatched.
    trigger = wallet.read_json(args.confirmation)
    start = r.cap._integer(trigger["monotonic_ns"], 1)
    stamp = r.cap._integer(trigger["time_ms"], 1)
    require(start <= args.entered_ns and trigger["arm_sha256"] == args.arm_pin
            and trigger["trial"] == args.trial and trigger["provider_unavailable"] is True
            and (args.trial == "route-preflight" or trigger["site_unavailable"] is True),
            "invalid or late confirmation")
    target.update(start_ms=stamp, confirmed_ns=str(start))
    phases = target["phases_ns"]
    last = start

    def mark(name):
        nonlocal last
        tick = monotonic_ns()
        phases[name] = tick-last
        last = tick

    plan, arm = verify_arm(args, rules)
    require(arm["outside_clock_sha256"] == trigger["outside_clock_sha256"]
            and arm["failed_provider_sha256"] == trigger["failed_provider_sha256"]
            and arm["survivor_sha256"] == trigger["survivor_sha256"]
            and plan["valid_from_ms"] <= arm["armed_ms"] <= stamp - 2*plan["clock_uncertainty_ms"]
            and stamp < plan["expires_ms"] and trigger["attempt_sha256"] == arm["attempt_sha256"],
            "stale or mixed trigger")
    source, dest = args.backup, args.output/"restore"
    # The confirmation belongs to the independent control drop. The fresh
    # receiver is deliberately outside it. Using args.output as the control
    # root makes the installed guard reject every restore, including preflight.
    op.storage(source, dest, args.confirmation.parent)
    space = os.statvfs(dest.parent)
    pin = arm["pin"]
    required = sum(r.cap._integer(pin[k],1) for k in ("archive_bytes","bytes"))
    require(space.f_bavail*space.f_frsize >= required+r.cap._integer(arm["store_bytes"],1)+r.FLOOR,
            "insufficient actual restore space")
    target.update(arm_sha256=args.arm_pin, confirmation_sha256=op.FP(trigger),
                  provider_unavailable=True, archive_sha256=r.DIGEST(pin["archive_sha256"]),
                  archive_bytes=pin["archive_bytes"],
                  expected=arm["checkpoint"], admission_sha256=args.admission_pin)
    target.update({k:arm[k] for k in ("attempt_sha256","survivor_sha256","failed_provider_sha256",
                                      "route_sha256","outside_clock_sha256")})
    mark("dispatch")
    if args.trial == "route-preflight":
        request = dict(version=cold.VERSION, slot=0, pin=pin, checkpoint=arm["checkpoint"],
                       isolated_tip=arm["isolated_tip"], provider_sha256=plan["provider_sha256"],
                       attempt_sha256=args.attempt)
        timing = cold.recover(source, dest, request)
        require(timing["complete"] and not timing["reference"] and not timing["offline_unavailable_copy"]
                and sum(timing["phases_ns"].values()) == timing["elapsed_ns"], "partial reader")
        phases.update(timing["phases_ns"])
        last += timing["elapsed_ns"]
    else:
        isolated_restore(source, dest, arm, mark)
    outcome = wallet.read_json(dest/"outcome.json")
    require(outcome["checkpoint"] == arm["checkpoint"] and outcome["native_signer"] is False
            and (dest/"received.zip").stat().st_size == pin["archive_bytes"], "unmatched receipt")
    space = os.statvfs(dest)
    require(space.f_bavail*space.f_frsize >= r.FLOOR, "free floor lost")
    receipt = dict(arm_sha256=args.arm_pin, trigger_sha256=op.FP(trigger), outcome=outcome)
    path = args.output/"verified-receipt.json"
    wallet.write_json(path, receipt)
    require(wallet.read_json(path) == receipt, "durable receipt differs")
    receipt_hash = cold.digest(path)
    mark("receipt_readback")
    target.update(finish_ms=op.now(), finished_ns=str(last), elapsed_ns=last-start,
                  receipt_sha256=receipt_hash, received_bytes=pin["archive_bytes"], restored=outcome["checkpoint"],
                  native_signer=False)
    require(set(phases)==set(rules["phases"]) and min(phases.values()) > 0
            and sum(phases.values()) == last-start <= rules["deadline_ns"] == op.LIMIT_NS
            and abs((target["finish_ms"]-stamp)*1_000_000-(last-start)) <= 1_000_000
            and target["finish_ms"] < plan["expires_ms"]-plan["clock_uncertainty_ms"],
            "incomplete, late or inconsistent timing")
    target["reader_complete"] = True


def main():
    entered = monotonic_ns()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", choices=["route-preflight","site-loss"])
    for flag in ("admission","arm","wheel","backup","confirmation","output"):
        parser.add_argument("--"+flag, type=Path, required=True)
    for flag in ("admission-pin","arm-pin","attempt"):
        parser.add_argument("--"+flag, required=True)
    parser.add_argument("--route-approval", type=Path)
    args = parser.parse_args()
    require(args.trial == "route-preflight" or args.route_approval is not None, "signed route check required")
    args.entered_ns = entered
    require(sys.flags.isolated and sys.platform=="linux", "isolated installed Linux reader required")
    args.output.mkdir(mode=0o700)
    target = dict(network="TEST",trial=args.trial,reader_complete=False,phases_ns={},
                  stage_pass=False,live_credit=0,attempt_sha256=args.attempt)
    try:
        measure(args, json.loads(PINS.read_bytes()), target)
    finally:
        if not target["reader_complete"]:
            target["hold_observed_ns"] = str(monotonic_ns())
        wallet.write_json(args.output/"operator-record.json", target)


if __name__ == "__main__":
    main()
