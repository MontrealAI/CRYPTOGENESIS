"""Read-only witness checks. No scheduling, fault, signing, spending or promotion authority."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from obligations import check_build, replay, RULES, FP, cold, op, wallet, require
import verify_site
from site_reader import r, stage


def route_receipt(approved, plan, pin):
    """Bind approval to the actual surviving route, not the ordinary slot-0 link sample."""
    admission = approved["admission"]
    receipt = approved["preflight"]
    sample = approved["surviving_route"]
    fixture = RULES["retained"][0]["pin"]
    hosts = admission["hosts"]
    for field in ("survivor_sha256","failed_provider_sha256","outside_clock_sha256","route_sha256"):
        require(r.DIGEST(sample[field]) == receipt[field] == admission[field], "substituted provider, clock or route")
    require(sample["admission_sha256"] == admission["admission_sha256"] == pin
            and sample["receiver_reservation_sha256"] == hosts[1]["reservation"]
            and sample["receiver_storage_sha256"] == hosts[1]["storage"]
            and sample["failed_site_sha256"] == hosts[0]["site"]
            and sample["clock_site_sha256"] == hosts[1]["site"] != hosts[0]["site"]
            and r.DIGEST(sample["provider_site_sha256"]) != hosts[0]["site"]
            and r.DIGEST(sample["backup_storage_sha256"]) not in {h["storage"] for h in hosts}
            and sample["survivor_sha256"] != sample["failed_provider_sha256"],
            "receiver, storage, provider or clock shares the failed dependency")
    require(approved["decision"] == "PASS" and receipt["reader_complete"] is True
            and receipt["stage_pass"] is False and r.cap._integer(receipt["live_credit"]) == 0
            and all(sample[k] is True for k in ("direct_intersite_read","no_failed_site_dependency",
                                              "fresh_caches","source_read_verified","clock_continuity_verified"))
            and sample["archive_sha256"] == fixture["archive_sha256"] == receipt["archive_sha256"]
            and sample["verified_bytes"] == fixture["archive_bytes"] == receipt["received_bytes"]
            and r.cap._integer(receipt["elapsed_ns"],1) <= op.LIMIT_NS
            and sample["available_through_ms"] >= plan["verification_until_ms"],
            "incomplete direct-route preflight")
    require(plan["valid_from_ms"] <= r.cap._integer(sample["measured_ms"],1) <= receipt["start_ms"]
            < receipt["finish_ms"] <= approved["approved_ms"] < plan["expires_ms"],
            "stale or late path observation")
    refs = [r.DIGEST(sample[k]) for k in ("network_observation_sha256", "backup_read_sha256",
                                          "clock_observation_sha256","custody_receipt_sha256")]
    require(len(set(refs)) == len(refs), "reused observation")
    times = sorted(r.cap._integer(t,1) for t in sample["rtt_us"])
    require(times, "missing RTT samples")
    return dict(route_receipt_sha256=FP(sample), archive_sha256=sample["archive_sha256"],
                source_read_Bps=sample["verified_bytes"]*1_000_000//r.cap._integer(sample["source_read_us"],1),
                direct_payload_bps=sample["verified_bytes"]*8_000_000//r.cap._integer(sample["direct_transfer_us"],1),
                p50_rtt_us=times[(len(times)-1)//2],p95_rtt_us=times[(95*len(times)+99)//100-1],
                samples=len(times), elapsed_ns=receipt["elapsed_ns"])


def prebooking(args):
    """Call only with the existing authenticated preflight, before outage scheduling."""
    check_build(args.wheel)
    plan, _, checked = stage.admit(args.admission,args.pin)
    before = wallet.read_json(args.directory/"route-preflight"/"signed.json")
    if args.action in ("route","freeze","armed"):
        stage.site_preflight.fresh(plan,checked["slots"],op.now())
    args.capture_pin = None
    result = verify_site.verify(args)
    require(result["preflight_reconciled"] is True and result["live_credit"] == 0, "preflight unverified")
    route = route_receipt(before["observed"],plan,args.pin)
    if args.action in ("route","freeze","armed"):
        require(before["observed"]["approved_ms"]+2*plan["clock_uncertainty_ms"] <= op.now(),
                "preflight approval is still in the future")
    return dict(preflight_sha256=FP(before), route=route, launch_authorized=False, live_credit=0)


def commit_cut(paths, preflight, pin):
    """Use only the public histories at the closed duty barrier, on separate verification storage."""
    manifests = [wallet.read_json(path/"site-ready.json")["manifest"] for path in paths]
    manifest = manifests[0]
    require(manifest == manifests[1] and manifest["admission_sha256"] == pin,
            "different admission or enrollment manifest")
    cut = replay(paths,stop_at_cut=True)
    require([p["chain_id"] for p in manifest["pools"]] == [p["chain_id"] for p in cut["checkpoints"]],
            "different admitted chains")
    return dict(network="TEST", admission_sha256=pin, manifest_sha256=FP(manifest),
                route_receipt_sha256=preflight["route"]["route_receipt_sha256"],
                route_preflight_sha256=preflight["preflight_sha256"],cut=cut)


def check_arm(commitment, arm, plan, approved_ms):
    order = arm["outage_order"]
    require(r.DIGEST(order["authorization_sha256"]) and order["test_only"] is True
            and order["failed_slot"] == 0 and type(order["failed_slot"]) is int
            and order["route_preflight_sha256"] == commitment["route_preflight_sha256"]
            and approved_ms+2*plan["clock_uncertainty_ms"] < r.cap._integer(order["booked_ms"],1)
            <= arm["armed_ms"] < plan["expires_ms"], "outage booked before physical approval")
    require(arm["trial"] == "site-loss" and arm["funded_cut_sha256"] == FP(commitment)
            and arm["admitted_schedule_sha256"] == commitment["manifest_sha256"]
            and arm["route_preflight_sha256"] == commitment["route_preflight_sha256"]
            and arm["route_receipt_sha256"] == commitment["route_receipt_sha256"]
            and arm["checkpoint"] == commitment["cut"]["checkpoints"][0],
            "changed funding, history, active route or checkpoint")


def verify(args):
    pin = args.capture_pin
    report = prebooking(args)
    if args.action == "route":
        return report
    paths = [args.directory/f"pool-{i}"/"native" for i in (0,1)]
    if args.action == "freeze":
        for path in paths:
            require((path/"seals/00000415").is_dir() and not (path/"seals/00000416").exists()
                    and not any((path/"verified-feed").glob("[0-9]*.json")),
                    "expected the closed h415 barrier before any decision")
        commitment = commit_cut(paths,report,args.pin)
        return dict(commitment=commitment, funded_cut_sha256=FP(commitment),live_credit=0,
                    launch_authorized=False)
    plan, _, _ = stage.admit(args.admission,args.pin)
    before = wallet.read_json(args.directory/"route-preflight"/"signed.json")
    frozen = wallet.read_json(args.directory/"funded-cut.json")
    commitment = frozen["commitment"]
    packet = wallet.read_json(args.directory/"site-loss"/"arm.json")
    arm = packet["observed"]
    manifest = packet["manifest"]
    require(commitment["admission_sha256"] == args.pin
            and commitment["route_preflight_sha256"] == report["preflight_sha256"]
            and commitment["route_receipt_sha256"] == report["route"]["route_receipt_sha256"]
            and frozen["funded_cut_sha256"] == FP(commitment)
            and FP(manifest) == commitment["manifest_sha256"]
            and [x["chain_id"] for x in manifest["pools"]] == [x["chain_id"] for x in commitment["cut"]["checkpoints"]]
            and all(arm[k] == before["observed"]["admission"][k] for k in
                    ("survivor_sha256","failed_provider_sha256","outside_clock_sha256","route_sha256")),
            "wrong preflight, source, manifest or outside clock")
    r.attest(plan,manifest,"site-arm-site-loss",arm,packet["approvals"])
    check_arm(commitment,arm,plan,before["observed"]["approved_ms"])
    if args.action == "armed":
        require(commit_cut(paths, report, args.pin)==commitment and
                all(not (path/"seals/00000416").exists() for path in paths),
                "signed freeze differs from open obligations")
        now = op.now()
        require(arm["armed_ms"]+2*plan["clock_uncertainty_ms"] <= now
                and now+op.LIMIT_NS//1_000_000+plan["clock_uncertainty_ms"] < plan["expires_ms"],
                "unconfirmed arm or insufficient remaining window")
        return dict(funded_cut_sha256=FP(commitment),arm_sha256=FP(packet),
                    launch_authorized=False,live_credit=0)
    if args.action == "reconcile":
        result = replay(paths,frozen=commitment["cut"])
        return dict(funded_cut_sha256=FP(commitment),obligation_replay_sha256=FP(result),
                    obligations=result,launch_authorized=False,live_credit=0)
    args.capture_pin = r.DIGEST(pin)
    verdict = verify_site.verify(args)
    require(verdict["native_and_site_reconciled"] is True,"independent site checks failed")
    verified = replay(paths,frozen=commitment["cut"])
    signed = wallet.read_json(args.directory/"site-loss"/"signed.json")
    require(signed["observed"]["funded_cut_sha256"] == FP(commitment)
            and signed["observed"]["obligation_replay_sha256"] == FP(verified),
            "witness did not sign this funded cut and closure replay")
    return dict(witness=verdict, funded_cut_sha256=FP(commitment),obligations=verified,
                production_authorized=False, launch_authorized=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("route","freeze","armed","reconcile","verify"))
    for field in ("directory","admission","wheel","output"):
        parser.add_argument("--"+field,type=Path,required=True)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--capture-pin")
    arguments=parser.parse_args()
    wallet.write_json(arguments.output,verify(arguments))
