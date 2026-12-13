"""Read-only handoff from an installed TEST export to the federation verifier.

Run with the isolated, verified install. Authenticate the original archive,
source/tree, wheel and provider externally first. This never signs, starts a
validator, upgrades a legacy receipt, or authorizes a deployment.
"""
import argparse
from copy import deepcopy
import gzip
from hashlib import file_digest
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
if __package__:
    from . import federation_capacity as cap, host_ladder
    from .exact_clock import phase
else:
    sys.path.insert(0, str(HERE))
    import federation_capacity as cap
    import host_ladder
    from exact_clock import phase


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def retention(data, audit, proof_bytes=cap.PROOF_BYTES):
    """Independently add the recorded inventories and match signed rotation boundaries."""
    tip = audit["checkpoint"]
    rows = data["checkpoints"]
    require(data["campaign_body_completed"] is True and data["chain_id"] == tip["chain_id"]
            and data["tip"] == tip["tip"] and len(rows) == tip["height"]
            and data["capacity_bytes"] == proof_bytes, "incomplete retention trace")
    total = legacy = 0
    for h, row in enumerate(rows, 1):
        require(len(row) == 5 and all(type(n) is int and n > 0 for n in row)
                and h == row[0] and row[4] == total + row[3], "proof checkpoint mismatch")
        total += row[3]
        legacy += row[2]
    draws = audit["verified_elections"]
    rotations = [[b["epoch"], b["height"], rows[b["height"]-1][4] - rows[a["height"]-1][4]]
                 for a, b in zip(draws, draws[1:])]
    require(total == data["reserved_bytes"] <= proof_bytes and data["rotations"] == rotations
            and legacy == data["legacy_layout_bytes_for_same_manifests"]
            and 0 < data["saved_bytes"] == legacy - total
            and data["remaining_bytes"] == proof_bytes - total, "unreconciled public proof bytes")


def profile(samples, summary):
    peak = last = 0
    low = summary["workspace_free_bytes_start"]
    counters = {}
    with samples.open() as source:
        for record in map(json.loads, source):
            ts = record["observed_at_ms"]
            require(type(ts) is int and ts > last, "missing or reversed wall clock")
            last = ts
            low = min(low, record["workspace_free_bytes"])
            peak = max(peak, sum(p["pss_kib"] or 0 for p in record["processes"]))
            for p in record["processes"]:
                if p["disk_io"] is not None:
                    counters[p["pid"], p["start_ticks"]] = p["disk_io"]
    io = {key: sum(r[key] for r in counters.values()) for key in ("read_bytes", "write_bytes")}
    require(0 < peak == summary["peak_sampled_process_pss_kib"] and low == summary["workspace_free_bytes_minimum_sampled"]
            and summary["workspace_free_bytes_start"] - low == summary["peak_sampled_workspace_growth_bytes"]
            and io == summary["sampled_disk_io_bytes_lower_bound"], "unreconciled resource trace")


def refuse_mutations(receipt, verify):
    """Exercise the consumer itself, even with re-serialized, apparently green inputs."""
    fields = (
        "checks.full_preflight_window", "checks.retained_public_bytes", "checks.rotation_and_fencing",
        "checks.resource_split", "checks.durable_retirement", "checks.proof_faults",
        "duty_window.last_selection_epoch", "duty_window.end_height", "duty_window.performed",
        "duty_audit.observed_heights", "duty_audit.counts.performed_duties", "duty_audit.queued_17_test",
        "duty_audit.key_events", "duty_audit.exit_events", "duty_audit.successor_signed",
        "keyless_prefix_replay_height", "metrics.shared_pool_bytes", "metrics.same_subsets_legacy_bytes",
        "metrics.bytes_per_checkpoint", "metrics.duty_resource_cost.first_ms", "metrics.duty_resource_cost.last_ms",
        "metrics.duty_resource_cost.peak_ms", "metrics.duty_resource_cost.samples", "metrics.kernel_oom_kills",
        "metrics.cold_recovery_ms", "metrics.peak_pss_kib", "metrics.mean_cpu_cores",
        *(f"metrics.duty_resource_cost.{group}.{counter}" for group in ("driver_and_launcher", "operators")
          for counter in ("processes", "sampled_cpu_seconds", "sampled_write_bytes", "pss_kib_at_combined_peak")),
    )
    for path in fields:
        for remove in (False, True):
            row = deepcopy(receipt)
            names = path.split(".")
            row_part = row
            for name in names[:-1]:
                row_part = row_part[name]
            original = row_part.pop(names[-1])
            if not remove:
                row_part[names[-1]] = (False if original is True else [] if isinstance(original, (list, dict))
                                       else -1)
            try:
                verify(row)
            except (KeyError, TypeError, ValueError, IndexError, AttributeError):
                continue
            raise ValueError(f"accepted altered producer field {path} (removed={remove})")
    return len(fields) * 2


def replay(public, target):
    """Fresh outputs only. Never replay into the preserved archive."""
    generated = {"certificate-duties.json", "certificate-transcript-recheck.jsonl", "first-checkpoint.json",
                 "terminal-checkpoint.json", "reconciliation.json", "keyless-duty-audit.json", "verified-local-stage.json"}
    require(not any(f.is_symlink() for f in public.rglob("*")), "linked files in exported history")
    shutil.copytree(public, target, ignore=lambda path, names: generated if Path(path) == public else set())
    subprocess.run(["bash", HERE / "replay.sh", sys.executable, target], check=True)
    audit_path = target / "keyless-duty-audit.json"
    with audit_path.open("xb") as out:
        subprocess.run([sys.executable, "-I", HERE / "audit_duties.py", target], check=True, stdout=out)
    for name in sorted(generated - {"verified-local-stage.json"}):
        require(digest(public / name) == digest(target / name), f"independent replay mismatch for {name}")
    return read(audit_path)


def check(stage, source, tree, diagnostic, size=None, pin=None, subset_pin=None, draw_pin=None):
    operators, epochs, verify = {7: (7, 12, cap.diagnostic_seven), 9: (9, 12, cap.diagnostic_nine),
                                 None: (100, 160, cap._trial)}[diagnostic]
    plan = cap.PLAN
    if size is not None:
        require(diagnostic is None and digest(stage / "stage-plan.json") == pin, "need original host plan pin")
        plan = read(stage / "stage-plan.json")
        host_ladder.validate(plan, size, source, tree)
        operators, epochs = size, plan["stage"]["epochs"]
        if plan.get("schema") == "docket-184-exact-v2":
            import exact_duty
            from exact_ladder import bind_genesis
            exact_duty.require_draw(stage/"native", plan["stage"], draw_pin)
            bind_genesis(read(stage/"native/genesis.json"),plan["stage"])
    proof_bytes = plan["runtime"]["public_proof_reservation_bytes"]
    public = stage / "native"
    receipt = read(public / "verified-local-stage.json")
    from qualification import committee_evidence
    report = committee_evidence.read(public / "report.json", identity=(source, tree),
                                     checkpoint=receipt["duty_audit"]["checkpoint"],
                                     stdout_sha256=read(stage / "profile-summary.json")["campaign_stdout_sha256"])
    fixture = report["scope"] == committee_evidence.FIXTURE
    require(fixture == (read(public / "genesis.json")["name"] == committee_evidence.FIXTURE),
            "inconsistent offline fixture label")
    require((report["source"], report["tree"]) == (source, tree) and report["peer_instances"] == operators
            and report["duty_coverage"] == receipt["duty_window"] and report["retired_restart_refused"] is True
            and report["shared_certified_proof_reservation_bytes"] == proof_bytes
            and report["shared_refetchable_proof_cache_slots"] == plan["runtime"]["refetchable_cache_slots"]
            and read(stage / "stage-plan.json") == plan, "wrong install, plan, or window")
    binding = dict(source=source, tree=tree,
            report_sha256=digest(public / "report.json"), checkpoint_sha256=cap.fingerprint(report["checkpoint"]),
            diagnostic=fixture or diagnostic is not None)
    if size is not None:
        require(not fixture and digest(stage / "campaign-stdout.json") == binding["report_sha256"],
                "wrong scale runner output")
        binding.update(host_ladder.bind(plan, report, read(public / "rotation-preflight.json"), receipt["duty_audit"]))
        def verify(candidate):
            host_ladder.check_receipt(candidate, plan, binding)
    require(receipt["campaign_export"] == binding, "wrong TEST report or diagnostic binding")
    if fixture:
        require(diagnostic is None and receipt["scope"] == committee_evidence.FIXTURE, "invalid fixture scope")
        verify = cap.check_100_structure
    paid = "smoke_schedule" in report or "paid_seven" in receipt
    if paid:
        require(diagnostic == 7 and not fixture and report["smoke_schedule"] == "paid-seven-v1"
                and digest(stage / "campaign-stdout.json") == digest(public / "report.json"),
                "wrong paid smoke scope or output")
        verify = cap.diagnostic_paid_seven
    verify(receipt)
    extra = {}
    if size is not None:
        require(subset_pin and digest(public / "proof-subsets/manifest.json") == subset_pin,
                "require the original subset manifest")
        with phase("restore_and_verify_subsets"):
            restored = json.loads(subprocess.check_output([sys.executable, "-IB", HERE / "subset_replay.py",
                                                          public, subset_pin]))
            require(restored["complete"] is True and restored["checkpoint"] == report["checkpoint"]
                    and restored["logical_bytes"] == receipt["metrics"]["shared_pool_bytes"], "subset mismatch")
        if plan.get("schema") == "docket-184-exact-v2":
            extra.update(administrators=report["administrators"], independent_sites_verified=0,
                         duration_s=read(stage/"profile-summary.json")["elapsed_s"])
        extra.update(subsets=restored, host_sha256=pin, included_identities=len(receipt["duty_window"]["certificate_included"]),
                     simultaneous=len(receipt["duty_window"]["common_synchronized"]),
                     performers=len(receipt["duty_window"]["performed"]), binding=binding)
    if paid or operators >= 9:
        restart = read(public / "parked-restart.json")
        require(restart == receipt["parked_restart"] and cap.worker_publication(restart, receipt["duty_window"]["end_height"]),
                "incomplete parked worker evidence")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        work = root / "stage"
        work.mkdir()
        with phase("copy_and_replay"):
            audit = replay(public, work / "native")
        recovery = read(public / "keyless-reconstruction.json")
        require(recovery["native_signer"] is False and recovery["checkpoint"] == audit["checkpoint"]
                and read(public / "observed-refusals.json")["retired TLS leaf"]["certified_height"]
                == audit["exit_events"][0][0], "recovery or credential fence mismatch")
        retention(read(public / "public-retention.json"), audit, proof_bytes)
        with phase("participation_and_terminal"):
            if size is not None:
                if plan.get("schema") == "docket-184-exact-v2":
                    from exact_history import read as history
                    reconciliation = history(work / "native/reconciliation.json", plan["stage"]["terminal"])
                else:
                    reconciliation = read(work / "native/reconciliation.json")
                host_ladder.terminal(reconciliation, report)
                if plan.get("schema") == "docket-184-exact-v2":
                    counted = exact_duty.account(stage, plan, pin, draw_pin, report, receipt, reconciliation)
                    exact_duty.require_account(counted, plan, receipt, pin, draw_pin)
                    extra.update(draw_sha256=draw_pin, participation=counted)
                    if operators == 250:
                        import combined_readback
                        extra["combined_service"] = combined_readback.verify(stage, plan, receipt, report["blocks"])
                del reconciliation
        with phase("inflate_and_rebuild"):
            shutil.copyfile(stage / "stage-plan.json", root / "stage-plan.json")
            for name in ("profile-summary.json", "kernel-start.txt", "kernel-end.txt"):
                shutil.copyfile(stage / name, work / name)
            samples = work / "profile-samples.jsonl"
            with gzip.open(stage / "profile-samples.jsonl.gz") as compressed, samples.open("xb") as dst:
                shutil.copyfileobj(compressed, dst)
            profile(samples, read(work / "profile-summary.json"))
            rebuilt = json.loads(subprocess.check_output([sys.executable, HERE / "check_stage.py", work,
                                                          str(operators), str(epochs), source, tree]))
            require(cap.fingerprint(receipt) == cap.fingerprint(rebuilt), "producer differs from raw evidence")
    if diagnostic or fixture:
        try:
            cap._trial(receipt)
        except (KeyError, ValueError):
            pass
        else:
            raise ValueError("diagnostic gained admission")
    return {**extra, "source": source, "tree": tree, "diagnostic": fixture or diagnostic is not None, "operators": operators, "epochs": epochs,
            "qualifying_trials": 0 if fixture or diagnostic else 1, "admission_authorized": False,
            "receipt_sha256": digest(public / "verified-local-stage.json"), "fingerprint": cap.fingerprint(receipt),
            "refused_mutations": refuse_mutations(receipt, verify), "replayed": audit["checkpoint"]["height"],
            "duties": audit["counts"], "metrics": receipt["metrics"]}


def reader_mode(stage, size, pin, source, tree):
    # 250 exists in both campaigns. Only the published, validated host plan
    # selects the aggregate codec and the streamed reconciliation format.
    if size is None:
        return None
    path = stage / "stage-plan.json"
    require(digest(path) == pin, "need original host plan pin")
    plan = read(path)
    host_ladder.validate(plan, size, source, tree)
    return str(size) if plan["schema"] == "docket-184-exact-v2" else None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--tree", required=True)
    parser.add_argument("--diagnostic", type=int, choices=(7, 9))
    parser.add_argument("--stage-size", type=int)
    parser.add_argument("--plan-sha256")
    parser.add_argument("--subset-sha256")
    parser.add_argument("--draw-sha256")
    parser.add_argument("--paid-seven-v1", action="store_true")
    args = parser.parse_args()
    require(sys.flags.isolated and __debug__, "require isolated installed interpreter with assertions")
    if args.paid_seven_v1:
        require(args.diagnostic == 7 and "paid_seven" in read(args.stage / "native/verified-local-stage.json"),
                "require the paid-seven-v1 diagnostic")
    import exact_io, os
    mode = reader_mode(args.stage, args.stage_size, args.plan_sha256, args.source, args.tree)
    if mode:
        os.environ["EXACT_N"] = mode
        if "RUNNER_TEMP" in os.environ:
            require(os.stat(os.environ["RUNNER_TEMP"]).st_dev == os.stat(".").st_dev,
                    "unmeasured replay temporary filesystem")
            os.environ["TMPDIR"] = os.environ["RUNNER_TEMP"]
    else:
        os.environ.pop("EXACT_N",None)
    from contextlib import nullcontext
    staging = nullcontext()
    if mode:
        import route_meter, tempfile
        # Keep the bridge's own temporary workspace and its subset subprocess
        # on the same filesystem that the clean VM just measured.
        work = os.environ.get("RUNNER_TEMP", tempfile.gettempdir())
        os.environ["TMPDIR"] = tempfile.tempdir = work
        staging = route_meter.sample(args.stage,"bridge",work)
    with staging, exact_io.reader(), phase("installed_bridge"):
        print(json.dumps(check(args.stage, args.source, args.tree, args.diagnostic, args.stage_size, args.plan_sha256, args.subset_sha256, args.draw_sha256), sort_keys=True, indent=2))
