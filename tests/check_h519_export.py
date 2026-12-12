"""Run from a clean checkout with the installed -I interpreter and assertions on.

First generate an offline fixture with tests/offline_h519.py NINE/native WORK LIB.
Then run this script with NINE/native WORK NEW-DIRECTORY LIB. The only reusable
output is the zero-credit regression summary on stdout. All simulated counters,
receipts and profile rows are temporary and never supply federation evidence.
"""
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import codec
from qualification import committee_evidence as ev
from qualification.consensus_scale_ramp import source_identity

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts" / "scale_test"
sys.path.insert(0, str(HERE))
from offline_h519 import template
sys.path.insert(0, str(SCRIPTS))
import federation_stage


def read(path):
    return json.loads(path.read_bytes())


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")+b"\n"


def write(path, obj):
    with path.open("xb") as target:
        target.write(raw(obj))


def prepare(original, work, out, lib, source, tree):
    data = read(work / "input.json")
    assert data["scope"] == ev.FIXTURE and read(work / "native/genesis.json")["name"] == ev.FIXTURE
    names = data.pop("roles")
    forecast = read(work / "native/rotation-preflight.json")
    start = forecast["generated_at_ms"] + 1000
    end = start+316000
    window = dict(start_after_height=200, end_height=516, scheduled=names, performed=names, common_synchronized=names,
                  certificate_included=data.pop("certificate_included"), without_verified_duty=[],
                  selection_epoch_limit=160, last_selection_epoch=160, start_utc_ms=start, end_utc_ms=end)
    report = dict(template(original), **data)
    report.update(source=source, tree=tree, peer_instances=100, contact_records=100, duty_coverage=window,
                  contact_directory_sha256=sha256((work / "native/contacts/topology.json").read_bytes()).hexdigest(),
                  distinct_certified_application_signers=len({n for r in data["blocks"] for n in r["application_signers"]}))
    try:
        codec.canonical(report)
    except codec.CodecError as error:
        assert "structure exceeds" in str(error)
    else:
        raise AssertionError("expected original wire codec refusal")
    vector = out / "fixture.json"
    write(vector, report)
    capture = out / "capture"
    command = [sys.executable, SCRIPTS / "profile_memory.py", capture, sys.executable,
               "qualification.committee_rotation_campaign", out / "stage/native", "--libcrypto", lib,
               "--operators", "100", "--paged-contacts", "100", "--incremental-payees", "--bounded-follower-sync",
               "--share-runtime-code", "--share-public-proofs", "--duty-epochs", "160", "--coverage-first",
               "--require-disjoint", "--shared-public-proof-reservation", "335544320", "--offline-export-fixture", vector]
    stage = out / "stage"
    stage.mkdir()
    public = stage / "native"
    subprocess.run(command, check=True)
    measured = read(capture / "profile-summary.json")
    assert measured["return_code"] == 0 and not (capture / "stderr.log").read_bytes()
    assert (capture / "stdout.json").read_bytes() == (public / "report.json").read_bytes() == vector.read_bytes()
    assert ev.read(public / "report.json", stdout_sha256=measured["campaign_stdout_sha256"]) == report
    shutil.copytree(work / "native", public, dirs_exist_ok=True)
    for target in [out, stage]:
        shutil.copyfile(SCRIPTS / "stage-plan.json", target / "stage-plan.json")
    write(public / "duty-coverage.json", window)
    parked = read(original / "parked-restart.json")
    parked.update(scope=ev.FIXTURE, height=516, discovered_height=516, proof_count=516, indexed_verified=516,
                  role=data["permanently_exited"], tip=forecast["rotations"][-1]["tip"])
    write(public / "parked-restart.json", parked)
    for key in ("retirement-commands.json", "observed-refusals.json", "cold-proof-recovery.json"):
        shape = read(original / key)
        if key == "observed-refusals.json":
            shape["retired TLS leaf"]["certified_height"] = 517
        elif key == "cold-proof-recovery.json":
            shape.update(scope=ev.FIXTURE, checkpoint=data["blocks"][199]["checkpoint"])
        write(public / key, shape)
    # Substitute only labelled fixture measurements, never a failed run's profile.
    for cut in ("start", "end"):
        (stage / f"kernel-{cut}.txt").write_text("oom_kill 0\n")
    with (public / "local-runtime-samples.jsonl").open("wb") as dst:
        for row in data["blocks"]:
            h, tip = row["height"], row["checkpoint"]["tip"]
            runtimes = {n: dict(pid=1000+i, tip=tip, height=h, active=n in row["resulting"]) for i,n in enumerate(names)}
            dst.write(raw(dict(height=h, tip=tip, observed_at_ms=start+(h-200)*1000, runtimes=runtimes,
                               operation=row["operation"], submission_to_retention_ms=row["submission_to_retention_ms"])))
    samples = stage / "profile-samples.jsonl"
    with samples.open("xb") as dst:
        for i in range(3):
            processes = [dict(pid=1000+p, start_ticks=100+p, pss_kib=10000, cpu_seconds_to_date=1+i,
                              disk_io=dict(read_bytes=0, write_bytes=1000*i)) for p in range(102)]
            dst.write(raw(dict(observed_at_ms=start+1000*i, workspace_free_bytes=9000000000-i*500000000,
                               processes=processes, loopback=dict(rx_bytes=1000*i))))
    with gzip.open(stage / "profile-samples.jsonl.gz", "wb") as dst:
        dst.write(samples.read_bytes())
    write(stage / "profile-summary.json", dict(scope=ev.FIXTURE, return_code=measured["return_code"],
          campaign_stdout_sha256=measured["campaign_stdout_sha256"], child_cpu_seconds=500, elapsed_s=300,
          workspace_free_bytes_start=9000000000, workspace_free_bytes_minimum_sampled=8000000000,
          peak_sampled_workspace_growth_bytes=1000000000, peak_sampled_process_pss_kib=1020000,
          workspace_disk_floor_hit=False, sampled_disk_io_bytes_lower_bound=dict(read_bytes=0, write_bytes=204000),
          loopback_delta=dict(rx_bytes=2000)))
    return report


def controls(stage, report, commands):
    # Each reader must reject the bad bytes on its own. Re-pin stdout for
    # internally malformed records so a stale digest alone cannot win.
    path = stage / "native/report.json"
    profile = stage / "profile-summary.json"
    original = path.read_bytes()
    summary = profile.read_bytes()
    rows = report["blocks"]
    moved = rows.copy()
    moved[48], moved[49] = moved[49], moved[48]
    changed = deepcopy(report)
    changed["blocks"][88]["submission_to_retention_ms"] += 1
    wrong = deepcopy(report)
    wrong["blocks"][51]["checkpoint"]["chain_id"] = "a"*96+":"+"b"*96
    checkpoint = deepcopy(report)
    checkpoint["checkpoint"]["state_root"] = checkpoint["blocks"][-1]["checkpoint"]["state_root"] = "b"*96+":"+"a"*96
    cases = {
        "truncated": original[:-2], "missing_lf": original[:-1], "oversize": original+b" " * ev.MAX_REPORT_BYTES,
        "duplicate_key": b'{"blocks":[],'+original[1:], "missing": raw(dict(report, blocks=rows[:-1])),
        "reordered": raw(dict(report, blocks=moved)), "duplicate": raw(dict(report, blocks=rows[:40]+rows[39:])),
        "wrong_source": raw(dict(report, source="a"*40)), "wrong_tree": raw(dict(report, tree="b"*40)),
        "wrong_chain": raw(wrong), "wrong_checkpoint": raw(checkpoint), "timing": raw(changed),
        "malformed": raw(dict(report, blocks=[{}, *rows[1:]])),
    }
    try:
        for label, bad in cases.items():
            path.write_bytes(bad)
            if label != "timing":
                profile.write_bytes(raw(dict(json.loads(summary), campaign_stdout_sha256=sha256(bad).hexdigest())))
            else:
                profile.write_bytes(summary)
            for command in commands:
                result = subprocess.run(command, capture_output=True, timeout=30)
                # JSONDecodeError subclasses ValueError, but a subprocess
                # prints its concrete exception name for incomplete input.
                refusal = b"json.decoder.JSONDecodeError:" if label == "truncated" else b"ValueError:"
                assert result.returncode != 0 and refusal in result.stderr.splitlines()[-1], (label, result.stderr[-500:])
    finally:
        path.write_bytes(original)
        profile.write_bytes(summary)
    return list(cases)


def main(original, work, base, lib):
    assert sys.flags.isolated and __debug__
    source, tree = source_identity()
    base.mkdir()
    with TemporaryDirectory(dir=base) as tmp:
        out = Path(tmp)
        report = prepare(original, work, out, lib, source, tree)
        stage = out / "stage"
        public = stage / "native"
        print("offline file and stdout verified, replaying", file=sys.stderr, flush=True)
        subprocess.run(["bash", SCRIPTS / "replay.sh", sys.executable, public], check=True)
        with (public / "keyless-duty-audit.json").open("xb") as target:
            subprocess.run([sys.executable, "-I", SCRIPTS / "audit_duties.py", public], stdout=target, check=True)
        local = [sys.executable, SCRIPTS / "check_stage.py", stage, "100", "160", source, tree]
        bridge = [sys.executable, "-I", SCRIPTS / "receipt_bridge.py", stage, "--source", source, "--tree", tree]
        receipt = public / "verified-local-stage.json"
        with receipt.open("xb") as target:
            subprocess.run(local, stdout=target, check=True)
        row = read(receipt)
        assert row["scope"] == ev.FIXTURE and row["gate_pass"] and all(row["checks"].values()), row["checks"]
        cap = federation_stage.cap
        cap.check_100_structure(row)
        fingerprint = cap.fingerprint(row)
        try:
            federation_stage.verified_trial(row)
        except ValueError:
            pass
        else:
            raise AssertionError("offline receipt passed the live federation verifier")
        capacity = cap.evaluate(2, [], [row, row], verified_hosts=[], verified_trials=[fingerprint])
        assert not capacity["capacity_pass"] and capacity["accepted_trial_count"] == 0
        print("offline local and federation checks verified", file=sys.stderr, flush=True)
        cases = controls(stage, report, [local, bridge])
        result = json.loads(subprocess.check_output(bridge))
        assert result["fingerprint"] == fingerprint and result["replayed"] == 519
        assert result["refused_mutations"] == 70 and result["qualifying_trials"] == 0 and result["diagnostic"]
        assert not result["admission_authorized"] and source_identity() == (source, tree)
        print(json.dumps(dict(scope=ev.FIXTURE, source=source, tree=tree, qualifying_trials=0,
              admission_authorized=False, physical_operators=0, wire_structure_refused=True,
              original_shape_artifact=16597689679, installed_exit=0, stdout_equal=True,
              report_bytes=len(raw(report)), report_sha256=sha256(raw(report)).hexdigest(),
              checkpoint=report["checkpoint"], verified_checks=len(row["checks"]), duties=result["duties"],
              certified_replay=result["replayed"], structural_fingerprint=fingerprint,
              verified_trial_refused=True, capacity_accepted_trials=capacity["accepted_trial_count"],
              bridge_mutations_refused=result["refused_mutations"], refused_by_both_readers=cases,
              simulated_fields="processes, resources, faults, timings and lifecycle observations"),
              sort_keys=True, indent=2))


if __name__ == "__main__":
    main(*[Path(p).resolve() for p in sys.argv[1:]])
