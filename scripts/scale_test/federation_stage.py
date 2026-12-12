"""Run a single admitted TEST slot or independently check a completed stage.

Use the installed interpreter, from the exact reviewed checkout. The admission
digest comes through the existing authenticated channel, never from the
untrusted input folder. See site_preflight for required protected bindings.
The capture index includes native/site-ready.json and profile-samples.jsonl
per slot and a witness link_event with lost_ms, restored_ms and receipt_sha256.
No provisioning, dispatch or remote login.
"""
from argparse import ArgumentParser
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import time_ns

from qualification import federation_pool, federation_window
from qualification.consensus_scale_ramp import source_identity
from qualification.federation_schedule import LADDER, Profile
from qualification.validation_transcendence import require

if __package__:
    from . import federation_capacity as cap, host_snapshot, receipt_bridge, site_preflight, stack_cost, rehearsal
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import federation_capacity as cap
    import host_snapshot
    import receipt_bridge
    import site_preflight
    import stack_cost
    import rehearsal


def read(path):
    return json.loads(path.read_bytes())


def pinned(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, "public file differs from the independent pin")
    return json.loads(data)


def verified_trial(row):
    """Full duration and terminal checks apply even to a nominally green workflow."""
    try:
        cap._trial(row)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, OverflowError):
        require(False, "short or incomplete 100-validator trial")
    return cap.fingerprint(row)


def prerequisites(profile, pilot, prior, trials, hosts, authenticated):
    require(profile.members == 100 and profile.epochs == 160, "wrong ladder window")
    require(isinstance(trials, (list, tuple)) and len(trials) == 2 and all(isinstance(r, dict) for r in trials),
            "two complete TEST trial receipts required")
    require(isinstance(pilot, dict) and pilot.get("network") == "TEST" and pilot["site_attestations_verified"] is True
            and pilot["restored_checkpoint"] and pilot["replay"]["signed_observations"]
            and authenticated["independent_pilot_accepted"] is True
            and authenticated["pilot"] == cap.fingerprint(pilot), "independent rotating pilot required")
    site_preflight.check_pilot(pilot)
    rank = LADDER.index(profile.pools)
    if rank:
        previous = LADDER[rank-1]
        require(isinstance(prior, dict) and prior.get("stage_pass") is True and prior["network"] == "TEST"
                and prior["production_authorized"] is False and prior["profile"]["pools"] == previous
                and prior["profile"]["members"] == 100 and prior["profile"]["epochs"] == 160
                and prior["distinct_performers"] == previous * 100
                and len(prior["pools"]) == previous and all(p["performers"] == 100 for p in prior["pools"])
                and cap.fingerprint(prior) == authenticated["previous"], "prior federation milestone required")
        site_preflight.digest(prior.get("capture_sha256"))
        site_preflight.digest(prior.get("schedule_manifest_sha256"))
        require(prior.get("val_b_credit") is False and [r["slot"] for r in prior["pools"]] == list(range(previous))
                and all(r["duties"] == Profile(**prior["profile"]).count for r in prior["pools"])
                and len(prior["common_interval_ms"]) == 2 and 0 < prior["common_interval_ms"][0] < prior["common_interval_ms"][1],
                "prior stage missing concurrent duty evidence")
    else:
        require(prior is None, "the first federation stage has no predecessor")
    require(len(trials) == 2 and len(set(authenticated["trials"])) == 2
            and {verified_trial(r) for r in trials} == set(authenticated["trials"]),
            "two separate authenticated 100 trials required")
    disposition = cap.evaluate(profile.pools, hosts, trials, verified_hosts=authenticated["hosts"],
                               verified_trials=authenticated["trials"])
    require(disposition["capacity_pass"], str(disposition["reasons"]))
    return disposition


def admit(folder, digest):
    plan = pinned(folder / "admission.json", digest)
    require(plan["network"] == "TEST" and cap._integer(plan["incremental_spend_cents"]) == 0
            and plan["existing_authorized"] is True and plan["exclusive_custody_confirmed"] is True
            and plan["same_installed_build_verified"] is True
            and re.fullmatch("[a-z0-9][a-z0-9-]{7,95}", plan["run_id"]), "invalid TEST enrollment")
    require((plan["source"], plan["tree"]) == source_identity(), "checkout differs from authenticated build")
    site_preflight.digest(plan.get("wheel_sha256"))
    site_preflight.digest(plan.get("provider_sha256"))
    profile = Profile(**plan["profile"])
    require(asdict(profile) == plan["profile"], "incomplete profile")
    if profile.members == 49:
        prior = read(folder / "previous.json") if profile.pools > 2 else None
        return plan, profile, rehearsal.admit(profile, plan, read(folder / "hosts.json"), prior)
    required = ["pilot.json", "first-100.json", "repeat-100.json", "hosts.json"]
    if profile.pools > 2:
        required.append("previous.json")
    missing = [name for name in required if not (folder / name).is_file()]
    require(not missing, f"missing TEST receipts {missing}")
    pilot = read(folder / "pilot.json")
    trials = [read(folder / name) for name in ("first-100.json", "repeat-100.json")]
    prior = read(folder / "previous.json") if profile.pools > 2 else None
    hosts = read(folder / "hosts.json")
    checked = prerequisites(profile, pilot, prior, trials, hosts, plan["verified"])
    cap.reservation_window(hosts, plan)
    checked["slots"] = site_preflight.sites(plan, hosts)
    return plan, profile, checked


def counters():
    result = {}
    for line in Path("/proc/net/dev").read_text().splitlines():
        name, sep, fields = line.partition(":")
        if sep:
            columns = fields.split()
            result[name.strip()] = (int(columns[0]), int(columns[8]))
    return result


def start(directory, args, plan, profile, checked):
    slot = args.slot
    profile.roles(slot)
    site_preflight.fresh(plan, checked["slots"], time_ns()//1_000_000)
    allocation = next(h for h in checked["hosts"] if slot in h["pool_ids"])
    require(args.host_id == allocation["host_id"] and args.transport.is_dir()
            and plan["valid_from_ms"] <= time_ns()//1_000_000 < plan["expires_ms"], "wrong host or window")
    require(sys.flags.isolated and sys.platform == "linux", "use the isolated installed Linux interpreter")
    require(sha256(args.libcrypto.read_bytes()).hexdigest() == plan["provider_sha256"], "wrong provider")
    import sysconfig
    from zipfile import ZipFile
    require(sha256(args.wheel.read_bytes()).hexdigest() == plan["wheel_sha256"], "unapproved TEST wheel")
    with ZipFile(args.wheel) as wheel:
        for name in wheel.namelist():
            if ".dist-info/" not in name and not name.endswith("/"):
                require(Path(name).read_bytes() == wheel.read(name) == (Path(sysconfig.get_path("purelib")) / name).read_bytes(),
                        "installed application does not match the checkout")
    require(not directory.resolve().is_relative_to(args.transport.resolve())
            and not args.transport.resolve().is_relative_to(directory.resolve()), "separate custody and public transport")
    if args.action == "worker":
        require(os.environ.get("SOV_TEST_DISK_FREE_FLOOR_BYTES") == str(allocation["required"]["free_floor_bytes"])
                and os.environ.get("MALLOC_ARENA_MAX") == "2", "profiled worker environment required")
        current = host_snapshot.sample(directory.parent)
        require(all(current[k] >= allocation["required"][k] for k in cap.RESOURCES),
                "host no longer fits its assigned envelope at worker entry")
        exchange_type = rehearsal.RehearsalExchange if profile.members == 49 else site_preflight.SiteExchange
        exchange = exchange_type(args.transport, plan, args.pin, profile, checked["slots"], slot, directory)
        federation_pool.run(directory, args.libcrypto, profile, slot, exchange, cap.PROOF_BYTES)
        return
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    current = host_snapshot.sample(directory)
    require(all(current[k] >= allocation["required"][k] for k in cap.RESOURCES),
            "physical host no longer fits its assigned envelope")
    env = dict(os.environ, MALLOC_ARENA_MAX="2", CRYPTOGENESIS_BUNDLED_LIBCRYPTO=str(args.libcrypto),
               SOV_TEST_DISK_FREE_FLOOR_BYTES=str(allocation["required"]["free_floor_bytes"]))
    def kernel():
        return int(next(l.split()[1] for l in Path("/proc/vmstat").read_text().splitlines() if l.startswith("oom_kill ")))
    launched = time_ns()//1_000_000
    site_preflight.fresh(plan, checked["slots"], launched)
    oom, before = kernel(), counters()
    try:
        subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("profile_memory.py")), str(directory),
                        sys.executable, "federation-stage", str(directory / "native"), *sys.argv[3:]],
                       env=env, check=True)
    finally:
        after = counters()
        require(after.keys() == before.keys(), "interfaces changed")
        delta = {k: [a-b for a,b in zip(after[k], before[k])] for k in before}
        (directory / "host-observation.json").write_text(json.dumps({
            "launched_ms": launched, "finished_ms": time_ns()//1_000_000,
            "host_id": args.host_id, "kernel_oom_kills": kernel()-oom,
            "host_rx_tx_bytes_by_interface": delta, "admission_sha256": args.pin}, sort_keys=True))


def resources(stage, row, pin, plan, checked):
    limit = cap.LIMITS
    m, obs = read(stage / "profile-summary.json"), read(stage / "host-observation.json")
    p = read(stage / "native" / "public-retention.json")
    site_preflight.fresh(plan, checked["slots"], obs["launched_ms"])
    ready_at = read(stage / "native" / "site-ready.json")["verified_at_ms"]
    require(obs["launched_ms"] <= ready_at <= row["link_down_ms"] < row["link_up_ms"]
            < obs["finished_ms"] < plan["expires_ms"] - plan["clock_uncertainty_ms"],
            "incomplete host reservation through recovery")
    samples = stage / "profile-samples.jsonl"
    receipt_bridge.profile(samples, m)
    draws = read(stage / "native" / "rotation-preflight.json")["rotations"]
    receipt_bridge.retention(p, {"checkpoint": row["terminal"], "verified_elections": draws})
    window = read(stage / "native" / "duty-coverage.json")
    with samples.open() as raw, (stage / "native" / "local-runtime-samples.jsonl").open() as live:
        costs = stack_cost.split(map(json.loads, raw), map(json.loads, live), window)
    cap._split({"duty_resource_cost": costs, "peak_pss_kib": m["peak_sampled_process_pss_kib"],
                "cpu_seconds": m["child_cpu_seconds"], "loopback_bytes": m["loopback_delta"]["rx_bytes"],
                "disk_io_bytes_lower_bound": m["sampled_disk_io_bytes_lower_bound"]}, window, plan["profile"]["members"])
    cpu = m["child_cpu_seconds"] / m["elapsed_s"]
    calls = obs["host_rx_tx_bytes_by_interface"]
    require(obs["admission_sha256"] == pin and obs["kernel_oom_kills"] == 0 and m["return_code"] == 0
            and 0 < cpu <= limit["max_average_cpu_cores"] and 0 < m["peak_sampled_process_pss_kib"] <= limit["peak_pss_kib"]
            and m["workspace_disk_floor_hit"] is False and m["workspace_free_bytes_minimum_sampled"] >= limit["minimum_workspace_free_bytes"]
            and 0 < row["keyless_recovery_ms"] <= limit["max_cold_proof_recovery_ms"]
            and row["max_offer_to_retention_ms"] <= limit["max_offer_to_retention_ms"]
            and m["sampled_disk_io_bytes_lower_bound"]["write_bytes"] >= 0
            and calls and all(len(pair) == 2 and min(pair) >= 0 for pair in calls.values())
            and p["campaign_body_completed"] is True and p["tip"] == row["terminal"]["tip"]
            and p["chain_id"] == row["terminal"]["chain_id"] and p["capacity_bytes"] == cap.PROOF_BYTES
            and len(p["checkpoints"]) == row["terminal"]["height"]
            and 0 < p["reserved_bytes"] == sum(r[3] for r in p["checkpoints"]) <= cap.PROOF_BYTES,
            "resource, recovery, reservation or terminal failure")
    return {**obs, **m, "duty_resource_cost": costs, "mean_cpu_cores": cpu, "retained_public_bytes": p["reserved_bytes"],
            "proof_bytes_per_checkpoint": p["reserved_bytes"]/len(p["checkpoints"]),
            "rotation_growth_bytes": p["rotations"]}


def verify(directory, args, plan, profile, checked):
    # The separate witness retains the receipt index and clock uncertainty
    # after the exercise, independently from all untrusted site folders.
    evidence = pinned(directory / "capture.json", args.capture_pin)
    require(evidence["admission_sha256"] == args.pin and evidence["link_loss_observed"] is True
            and evidence["clock_uncertainty_ms"] <= plan["clock_uncertainty_ms"]
            and evidence["exclusive_custody_confirmed"] is True and len(evidence["pools"]) == profile.pools,
            "missing independent capture")
    stages, reports, pins = [], [], []
    for slot, capture in enumerate(evidence["pools"]):
        stage = directory / f"pool-{slot}"
        files = capture["sha256"]
        for name in ("host-observation.json", "profile-summary.json", "profile-samples.jsonl",
                     "native/federation.json", "native/site-ready.json",
                     "native/rotation-preflight.json", "native/local-runtime-samples.jsonl", "native/duty-coverage.json",
                     "native/public-retention.json", "native/observed-refusals.json", "native/keyless-reconstruction.json"):
            require(receipt_bridge.digest(stage / name) == files[name], "capture digest mismatch")
        report = read(stage / "native" / "federation.json")
        require(report["slot"] == slot and all(report[k] == plan[k] for k in ("source","tree","run_id","profile"))
                and plan["valid_from_ms"] <= report["link_down_ms"] < report["link_up_ms"] < plan["expires_ms"],
                "wrong window or mixed rehearsal")
        pins.append(files["native/recovery-witness-policy.json"])
        reports.append(report)
        stages.append(stage)
    output = federation_window.reconcile_all([s/"native" for s in stages], reports, profile,
                                             evidence["clock_uncertainty_ms"], pins)
    output["common_interval_ms"] = site_preflight.isolation(
        evidence, reports, [s/"native" for s in stages], evidence["clock_uncertainty_ms"])
    output["schedule_manifest_sha256"] = site_preflight.capture(
        [s/"native" for s in stages], reports, plan, args.pin, profile, checked["slots"])
    for row, stage in zip(output["pools"], stages, strict=True):
        row["metrics"] = resources(stage, row, args.pin, plan, checked)
        require(any(h["host_id"] == row["metrics"]["host_id"] and row["slot"] in h["pool_ids"]
                    for h in checked["hosts"]), "unallocated host")
    if profile.members == 49:
        output.update(rehearsal.verify(stages, evidence, output, plan, args.pin))
        output["intersite"] = checked["intersite"]
        replay = rehearsal.replay_commitment(output, args.capture_pin)
        if args.action == "replay":
            return {"stage_pass": False, "launch_authorized": False, "replay": replay}
        output.update(rehearsal.confirm(directory, plan, output, replay))
    elif args.action == "replay":
        require(False, "use verify for the original federation ladder")
    result = {**output, "network":"TEST", "stage_pass": True, "profile": asdict(profile), "source": plan["source"],
              "tree": plan["tree"], "run_id": plan["run_id"], "capture_sha256": args.capture_pin,
              "production_authorized":False, "val_b_credit":False}
    if profile.members == 49:
        result["public_metrics"] = rehearsal.public_metrics(result)
        if profile.pools > 2:
            previous = read(args.admission / "previous.json")
            rehearsal.predecessor(profile, previous, plan["verified"])
            result["prior_metrics"] = rehearsal.public_metrics(previous)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "start", "worker", "replay", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--admission", type=Path, required=True)
    parser.add_argument("--pin", required=True, help="independently retained SHA-256 of the current admission")
    parser.add_argument("--transport", type=Path)
    parser.add_argument("--slot", type=int)
    parser.add_argument("--host-id")
    parser.add_argument("--libcrypto", type=Path)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--capture-pin", help="independently retained SHA-256 for keyless verification")
    args = parser.parse_args()
    plan, profile, checked = admit(args.admission, args.pin)
    if args.action == "check":
        site_preflight.fresh(plan, checked["slots"], time_ns()//1_000_000)
        checks = (dict(headroom=[r["headroom"] for r in checked["hosts"]],
                       intersite=checked["intersite"], cold_protocol=plan["cold_protocol"])
                  if profile.members == 49 else {})
        print(json.dumps({**checks, "admission_sha256": args.pin, "capacity_pass": checked["capacity_pass"],
                          "pools": len(checked["slots"]), "required": checked["required"],
                          "site_draws_verified": False, "launch_authorized": False}, sort_keys=True))
    elif args.action in ("replay", "verify"):
        print(json.dumps(verify(args.directory, args, plan, profile, checked), sort_keys=True))
    else:
        require(None not in (args.slot, args.transport, args.host_id, args.libcrypto, args.wheel),
                "missing installed site arguments")
        start(args.directory, args, plan, profile, checked)


if __name__ == "__main__":
    main()
