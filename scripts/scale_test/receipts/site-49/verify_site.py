"""Independent, read-only supplement to the unchanged two-domain native verifier.

The authorized witness supplies the signed packets. No signing keys are read.
Checks alone never authorize dispatch, promotion or publication.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from site_reader import cold, op, r, replay_reservations, require, stage, wallet, PINS

HERE = PINS.parent


def arithmetic(data):
    program = "const c=require('./site_checks.cjs');const p=require('./plan.json');" \
              "console.log(JSON.stringify(c.replay(p,JSON.parse(require('fs').readFileSync(0,'utf8')))))"
    result = subprocess.run(["node", "-e", program], cwd=HERE, input=json.dumps(data),
                            capture_output=True, text=True, check=True, timeout=30)
    return json.loads(result.stdout)


def evidence_access(obs, row, plan):
    """Cross-check the independent holder's signed observation of the original output.

    reader_record verifies the raw file, receipt hash, trigger, arm and both
    signatures. No inferred topology from filesystem paths or device IDs.
    """
    a, route = obs["admission"], obs["surviving_route"]
    failed = a["hosts"][0]
    store = row["evidence_store"]
    require(r.DIGEST(store["site_sha256"]) == route["evidence_site_sha256"] != failed["site"]
            and r.DIGEST(store["storage_sha256"]) == route["evidence_storage_sha256"] != failed["storage"]
            and store["storage_sha256"] != route["backup_storage_sha256"]
            and store["witness_sha256"] == a["witness_sha256"]
            and store["outside_clock_sha256"] == row["outside_clock_sha256"] == a["outside_clock_sha256"]
            and store["attempt_sha256"] == row["attempt_sha256"]
            and store["receipt_sha256"] == row["receipt_sha256"]
            and store["target_excluded"] is True and store["direct_durable_readback"] is True
            and store["keyless_access_verified"] is True
            and r.cap._integer(store["available_through_ms"],1) >= plan["verification_until_ms"],
            "unavailable evidence store, different attempt or delayed receipt")
    observation = r.DIGEST(store["observation_sha256"])
    require(observation not in {row["receipt_sha256"], route["backup_read_sha256"],
                                route["clock_observation_sha256"], route["network_observation_sha256"]},
            "reused evidence observation")
    if row["trial"] == "site-loss":
        require(observation != obs["preflight"]["evidence_store"]["observation_sha256"],
                "reused preflight observation")
    return observation


def reader_record(folder, row, plan, manifest, trial):
    packet = wallet.read_json(folder/"arm.json")
    arm = packet["observed"]
    record = wallet.read_json(folder/"operator-record.json")
    require(packet["manifest"] == manifest and arm["trial"] == trial and arm["slot"] == 0
            and arm["receiver_slot"] == 1 and arm["plan_sha256"] == cold.digest(PINS)
            and arm["reader_sha256"] == cold.digest(HERE/"site_reader.py"),
            "wrong arm, target, schedule or reader")
    r.attest(plan, manifest, "site-arm-"+trial, arm, packet["approvals"])
    require(record["trial"] == trial and record["reader_complete"] is True and record["stage_pass"] is False
            and record["live_credit"] == 0 and all(k in row and op.FP(row[k]) == op.FP(v) for k,v in record.items())
            and record["arm_sha256"] == cold.digest(folder/"arm.json")
            and all(record[k] == arm[k] for k in ("attempt_sha256","survivor_sha256","failed_provider_sha256",
                                                  "outside_clock_sha256","route_sha256")),
            "signed observations differ from measured attempt")
    receipt = wallet.read_json(folder/"verified-receipt.json")
    trigger = wallet.read_json(folder/"confirmation.json")
    require(cold.digest(folder/"verified-receipt.json") == record["receipt_sha256"]
            and receipt["trigger_sha256"] == record["confirmation_sha256"] == op.FP(trigger)
            and receipt["arm_sha256"] == trigger["arm_sha256"] == record["arm_sha256"]
            and trigger["provider_unavailable"] is True and trigger["time_ms"] == record["start_ms"]
            and all(trigger[k] == arm[k] for k in ("attempt_sha256","survivor_sha256","failed_provider_sha256",
                                                  "outside_clock_sha256"))
            and str(trigger["monotonic_ns"]) == record["confirmed_ns"]
            and receipt["outcome"]["checkpoint"] == arm["checkpoint"] == record["restored"]
            and receipt["outcome"]["native_signer"] is False and trigger["trial"] == trial
            and record["archive_sha256"] == arm["pin"]["archive_sha256"]
            and record["archive_bytes"] == arm["pin"]["archive_bytes"]
            and arm["armed_ms"] + 2*plan["clock_uncertainty_ms"] <= record["start_ms"],
            "unbound trigger, receipt, checkpoint or backup")
    received = folder/"restore"/"received.zip"
    require(received.is_file() and not received.is_symlink() and received.stat().st_size == record["archive_bytes"]
            and cold.digest(received) == record["archive_sha256"], "missing retained keyless backup")
    if trial == "route-preflight":
        require([d["chain_id"] for d in manifest["pools"]] ==
                [x["checkpoint"]["chain_id"] for x in json.loads(PINS.read_bytes())["retained"]]
                and receipt["outcome"]["feed_records"] == 509
                and receipt["outcome"]["prefix"]["tip"] == arm["isolated_tip"]
                and receipt["outcome"]["request"]["pin"] == arm["pin"], "wrong route control")
    if trial == "site-loss":
        require(trigger["site_unavailable"] is True and receipt["outcome"]["feed_records"] == 0,
                "original site still available or early foreign proof")
        with TemporaryDirectory() as tmp:
            from site_reader import isolated_restore
            dest = Path(tmp)/"new"
            phases = []
            isolated_restore(received, dest, arm, phases.append)
            require(phases == list(cold.STEPS) and wallet.read_json(dest/"outcome.json") == receipt["outcome"],
                    "independent h415 recovery disagrees")
    return arm


def check_native(directory, native, live, manifest):
    """Reconcile height and time claims with the exact certified native files."""
    paths = [directory/f"pool-{i}"/"native" for i in (0,1)]
    reports = [wallet.read_json(path/"federation.json") for path in paths]
    rows = []
    for path in paths:
        with (path/"local-runtime-samples.jsonl").open() as stream:
            rows.append([json.loads(line) for line in stream])
    require(native["stage_pass"] is True and native["capture_sha256"] == live["capture_sha256"]
            and native["witness_sha256"] == live["independent_replay_sha256"]
            and native["distinct_performers"] == live["distinct_performers"] == 98
            and native["schedule_manifest_sha256"] == op.FP(manifest)
            and reports[0]["isolated"] == live["last_before"]
            and live["healthy_finality_ms"] == rows[1][415]["observed_at_ms"]
            and live["healthy_submission_ms"] == live["healthy_finality_ms"]-rows[1][415]["submission_to_retention_ms"]
            and live["workers_started_ms"] == min(wallet.read_json(x.parent/"host-observation.json")["launched_ms"]
                                                  for x in paths)
            and live["duty_start_ms"] == min(x["duty_start_ms"] for x in native["pools"])
            and live["duty_end_ms"] == max(x["duty_end_ms"] for x in native["pools"])
            and live["first_claim_ms"] == min(s[416]["observed_at_ms"]-s[416]["submission_to_retention_ms"] for s in rows)
            and live["closed_ms"] == max(s[419]["observed_at_ms"] for s in rows),
            "signed outage does not match certified native timeline")
    for i, pool in enumerate(native["pools"]):
        row = live["pools"][i]
        cut = paths[i]/"seals"/"00000416"
        anchor = wallet.read_json(cut/"manifest.json")["anchor"]
        seal = cold.c.proof_components.load(cut, "seal", anchor)["seal"]
        block = seal["native_block"]
        key = "healthy_certificate_sha256" if i else "resumption_certificate_sha256"
        require(op.FP(block["certificate"]) == live[key] and block["body"]["parent_hash"] == reports[i]["isolated"]["tip"]
                and pool["terminal"]["chain_id"] == row["chain_id"] and pool["terminal"]["height"] == row["terminal_height"]
                and row["provider_recovery_ns"] == pool["witness_cold"]["elapsed_ns"]
                and all(pool[k] == row[k] for k in ("slot","scheduled","live","performers","included","duties")),
                "wrong healthy or returning certificate or substituted duty report")
    resume = rows[0][415]
    require(resume["observed_at_ms"]-resume["submission_to_retention_ms"] >=
            live["site_restored_ms"]+2*live["clock_uncertainty_ms"], "premature affected-site finality")


def verify(args):
    plan, profile, checked = stage.admit(args.admission, args.pin)
    require((profile.pools,profile.members)==(2,49), "wrong TEST profile")
    op.verify_install(args.wheel, plan)
    hosts = replay_reservations(args.admission, plan)
    if getattr(args, "reservations_only", False):
        rules = json.loads(PINS.read_bytes())
        require(all(plan[k] == rules["build"][k] for k in ("source","tree","wheel_sha256","provider_sha256"))
                and all(cold.digest(Path(k)) == v for k,v in rules["source_files"].items()),
                "different receiver build")
        require(not args.capture_pin, "reservations cannot verify a capture")
        stage.site_preflight.fresh(plan,checked["slots"],op.now())
        return dict(reservations_through_replay=len(hosts), launch_authorized=False, live_credit=0)
    before = wallet.read_json(args.directory/"route-preflight"/"signed.json")
    obs, manifest = before["observed"], before["manifest"]
    a = obs["admission"]
    require([d["chain_id"] for d in manifest["pools"]] ==
            [x["checkpoint"]["chain_id"] for x in json.loads(PINS.read_bytes())["retained"]]
            and manifest["admission_sha256"] == a["admission_sha256"] == args.pin
            and manifest["run_id"] == plan["run_id"] and a["run_sha256"] == op.FP(plan["run_id"])
            and a["witness_sha256"] == plan["verified"]["witness_administrator_sha256"]
            and a["witness_domains"] == plan["verified"]["domain_acceptances"]
            and a["route_sha256"] == op.FP(r.route(plan,0))
            and a["window_start_ms"] == plan["valid_from_ms"] and a["window_end_ms"] == plan["expires_ms"]
            and [h["reservation"] for h in a["hosts"]] == [s["reservation_sha256"] for s in checked["slots"]]
            and a["links"] == sorted(plan["intersite"],key=lambda item:item["from_slot"])
            and all(a["build"][k] == plan[k] for k in ("source","tree","wheel_sha256","provider_sha256"))
            and "live" not in obs and obs["decision"] == "PASS", "wrong preflight or protected allocation")
    for i, redacted in enumerate(a["hosts"]):
        host = next(h for h in hosts if i in h["pool_ids"])
        require(all(redacted[k] == host[v] for k,v in (
                    ("site","site_acceptance_sha256"), ("admin","administrator_sha256"),
                    ("operator","operator_group_sha256"), ("operator_acceptance_sha256","operator_acceptance_sha256"),
                    ("custody","exclusive_custody_sha256"), ("journals","journal_custody_sha256"),
                    ("storage","storage_allocation_sha256"), ("from_ms","reserved_from_ms"),
                    ("through_ms","reserved_until_ms"), ("available_bytes","available_workspace_bytes"),
                    ("available_pss_kib","available_pss_kib"), ("available_millicores","available_cpu_millicores")))
                and redacted["measurement_sha256"] == host["measured_per_pool"]["sample_sha256"],
                "host, allocation or custody differs from admission")
    r.attest(plan,manifest,"route-preflight",obs,before["approvals"])
    reader_record(args.directory/"route-preflight",obs["preflight"],plan,manifest,"route-preflight")
    store = evidence_access(obs,obs["preflight"],plan)
    result = arithmetic(obs)
    result.update(preflight_evidence_sha256=store, preflight_phases_ns=obs["preflight"]["phases_ns"])
    if not args.capture_pin:
        return dict(result, preflight_reconciled=True, launch_authorized=False)
    path = args.directory/"site-loss"
    packet = wallet.read_json(path/"signed.json")
    values = packet["observed"]
    live = values["live"]
    manifest = wallet.read_json(args.directory/"pool-0/native/site-ready.json")["manifest"]
    require(packet["manifest"] == manifest and values["preflight_sha256"] == op.FP(before)
            and values["decision"] == "PASS" and live["clock_uncertainty_ms"] == plan["clock_uncertainty_ms"]
            and live["capture_sha256"] == args.capture_pin and "signed_disposition_sha256" not in live,
            "wrong authority or witness HOLD")
    r.attest(plan,manifest,"site-disposition",values,packet["approvals"])
    result.update(arithmetic(dict(obs,live=dict(live,signed_disposition_sha256=op.FP(packet)))))
    arm = reader_record(path,live["recovery"],plan,manifest,"site-loss")
    require(arm["route_preflight_sha256"] == op.FP(before) and arm["armed_ms"] == live["armed_ms"]
            and arm["admitted_schedule_sha256"] == op.FP(manifest), "different preflight or arm")
    native = stage.verify(args.directory,SimpleNamespace(action="verify",pin=args.pin,capture_pin=args.capture_pin),
                          plan,profile,checked)
    check_native(args.directory,native,live,manifest)
    recovery = live["recovery"]
    # The native window verifier derives "scheduled" from the union of
    # actual committee assignments. Enrollment comes from the checked profile.
    result.update(live_evidence_sha256=evidence_access(obs,recovery,plan),
                  live_phases_ns=recovery["phases_ns"], archive_sha256=recovery["archive_sha256"],
                  checkpoint=recovery["restored"], common_interval_ms=native["common_interval_ms"],
                  enrolled=profile.members*profile.pools, synchronized=native["live"], assigned=native["scheduled"],
                  duty_performing=native["distinct_performers"], certificate_included=native["included"],
                  verified_duties=sum(p["duties"] for p in native["pools"]))
    return dict(result,native_and_site_reconciled=True,signed_disposition_sha256=op.FP(packet),
                capture_sha256=args.capture_pin, launch_authorized=False)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("directory","admission","wheel"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--pin",required=True)
    parser.add_argument("--capture-pin")
    parser.add_argument("--reservations-only", action="store_true",
                        help="check the active admission through replay before any route trial")
    print(json.dumps(verify(parser.parse_args()),sort_keys=True))
