"""Enroll a matched direct control and a prospectively changed method without replacing C/D."""

import argparse
import json
from pathlib import Path
import os
import shutil
import tempfile
import time

import matched

PHASES = {
    "witness": ("witness.py", "witness-result.json"),
    "draft": ("draft-check.py", "draft-result.json"),
    "adverse": ("adverse.py", "adverse-result.json"),
    "revision": ("revision-check.py", "revision-result.json"),
}


def prepare(pair):
    pair = pair.resolve()
    source = Path(__file__)
    procedure = source.with_name("PROCEDURE-E.md")
    base = json.loads((pair / "pair.json").read_bytes())
    c = json.loads((pair / "C/policy.json").read_bytes())
    d = json.loads((pair / "D/policy.json").read_bytes())
    matched.check_inputs(pair / "C", c)
    matched.check_inputs(pair / "D", d)
    matched.ensure(c["public"] == d["public"] == base["public"] and c["gate"] == d["gate"] == base["gate"]
                   and c["retained"] is None and d["retained"] == base["retained_asset"], "original pair mismatch")
    target = pair / "comparisons"
    matched.ensure(not target.exists(), "direct or changed procedure already enrolled")
    with tempfile.TemporaryDirectory(dir=pair) as temp:
        staging = Path(temp) / "additional"
        staging.mkdir()
        for arm, origin in (("B", "C"), ("E", "D")):
            lab = staging / arm
            inputs = lab / "inputs"
            shutil.copytree(pair / origin / "inputs", inputs)
            (lab / "work").mkdir()
            policy = json.loads((pair / origin / "policy.json").read_bytes())
            policy["arm"] = arm
            if arm == "B":
                (inputs / "CONSTRUCT.md").unlink()
                del policy["public"]["CONSTRUCT.md"]
            else:
                shutil.copyfile(procedure, inputs / procedure.name)
                policy["public"][procedure.name] = matched.pinned(procedure, matched.hashfile(procedure))
                policy["procedure_sha256"] = matched.hashfile(procedure)
                policy["phase_recorder_sha256"] = matched.hashfile(source)
                (lab / "phases").mkdir()
            matched.write_json(lab / "policy.json", policy)
            matched.check_inputs(lab, policy)
        os.rename(staging, target)
    print(target)


def checkpoint(lab, phase):
    lab = lab.resolve()
    policy = json.loads((lab / "policy.json").read_bytes())
    matched.ensure(policy["arm"] == "E" and policy["phase_recorder_sha256"] == matched.hashfile(Path(__file__)), "unregistered E procedure")
    matched.check_inputs(lab, policy)
    matched.ensure(not (lab / "sealed.json").exists(), "construction already sealed")
    done = [name for name in PHASES if (lab / "phases" / name / "receipt.json").is_file()]
    matched.ensure(len(done) < len(PHASES) and list(PHASES)[:len(done)] == done
                   and list(PHASES)[len(done)] == phase, "phase order mismatch")
    work = lab / "work"
    solution = work / "solution.py"
    program, result = PHASES[phase]
    prior = lab / "phases" / "draft" / "solution.py"
    identity = (work / program)
    matched.ensure(identity.is_file() and not identity.is_symlink(), "public witness executable required")
    if phase == "witness":
        matched.ensure(not solution.exists(), "witness must precede draft source")
    else:
        matched.ensure(solution.is_file() and not solution.is_symlink(), "a regular draft/revision is required")
    if phase == "adverse":
        matched.ensure(matched.hashfile(solution) == matched.hashfile(prior), "draft changed before adverse exercise")
    before = matched.hashfile(solution) if solution.exists() else None
    check_pin = matched.hashfile(identity)
    # The check must create fresh recorded output under the same C/D tool boundary.
    output = work / result
    if output.exists() or output.is_symlink():
        matched.ensure(output.is_file() and not output.is_symlink(), "unsafe prior test output")
        output.unlink()
    start = matched.utc()
    cpu_begin = time.process_time_ns()
    elapsed = time.monotonic_ns()
    code = matched.operate(lab, ["python", "-B", program])
    cpu_cost = time.process_time_ns() - cpu_begin
    matched.ensure(code == 0, "phase command failed; original failure remains in the chargeable command log")
    matched.ensure(output.is_file() and not output.is_symlink() and isinstance(json.loads(output.read_bytes()), dict),
                   "phase did not write its JSON result")
    after = matched.hashfile(solution) if solution.exists() else None
    matched.ensure(before == after and matched.hashfile(identity) == check_pin, "phase executable unexpectedly changed enrolled source")
    phase_dir = lab / "phases" / phase
    with tempfile.TemporaryDirectory(dir=phase_dir.parent) as temp:
        snapshot = Path(temp) / phase
        snapshot.mkdir()
        files = [program, result]
        if after:
            files.append("solution.py")
        for name in files:
            shutil.copyfile(work / name, snapshot / name)
        if after:
            matched.ensure(matched.hashfile(snapshot / "solution.py") == after, "candidate changed during capture")
        matched.ensure(matched.hashfile(snapshot / program) == check_pin, "witness changed during capture")
        event = json.loads((lab / "commands.ndjson").read_text().splitlines()[-1])
        matched.ensure(event["argv_sha256"] == matched.digest(json.dumps(["python", "-B", program]).encode())
                       and event["returncode"] == 0, "unexpected phase command record")
        row = {"schema": "civilization.versioned-constructor-phase.v1", "phase": phase, "started": start,
               "finished": matched.utc(), "elapsed_ns": time.monotonic_ns()-elapsed, "controller_cpu_ns_through_check": cpu_cost,
               "phase_command": event, "outputs_sha256": {n:matched.hashfile(snapshot/n) for n in files}}
        if phase == "revision":
            row["draft_changed"] = after != matched.hashfile(prior)
        matched.write_json(snapshot / "receipt.json", row)
        os.rename(snapshot, phase_dir)
    print(phase_dir / "receipt.json")


def verify_e(lab):
    lab = lab.resolve()
    policy = json.loads((lab / "policy.json").read_bytes())
    matched.ensure(policy.get("phase_recorder_sha256") == matched.hashfile(Path(__file__)), "phase recorder pin mismatch")
    events = [json.loads(s) for s in (lab / "commands.ndjson").read_text().splitlines()]
    prior = None
    original = None
    final = None
    for name in PHASES:
        phase_dir = lab / "phases" / name
        row = json.loads((phase_dir / "receipt.json").read_bytes())
        matched.ensure(row["phase"] == name and (prior is None or row["started"] >= prior)
                       and row["phase_command"] in events, "unregistered or reordered phase")
        for filename, expected in row["outputs_sha256"].items():
            matched.pinned(phase_dir / filename, expected)
        prior = row["finished"]
        if name == "draft":
            original = row["outputs_sha256"]["solution.py"]
        if name == "adverse":
            matched.ensure(row["outputs_sha256"]["solution.py"] == original, "adverse did not use enrolled draft")
        if name == "revision":
            final = row["outputs_sha256"]["solution.py"]
            matched.ensure(row["draft_changed"] == (final != original), "revision diff receipt mismatch")
    matched.ensure(final == matched.hashfile(lab / "work/solution.py"), "source changed after final phase")
    return {"draft_sha256":original, "final_sha256":final, "draft_changed":original != final,
            "phase_receipts_sha256":{n:matched.hashfile(lab/"phases"/n/"receipt.json") for n in PHASES}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    for verb in ("prepare","phase","seal-e","verify-e"):
        p=sub.add_parser(verb)
        p.add_argument("directory",type=Path)
        if verb=="phase":
            p.add_argument("stage",choices=PHASES)
    args=parser.parse_args()
    if args.action=="prepare":
        prepare(args.directory)
    elif args.action=="phase":
        checkpoint(args.directory,args.stage)
    elif args.action=="seal-e":
        result=verify_e(args.directory)
        matched.seal(args.directory)
        result["common_seal_sha256"]=matched.hashfile(args.directory/"sealed.json")
        matched.write_json(args.directory/"procedure-sealed.json",result)
    else:
        matched.verify(args.directory)
        result=verify_e(args.directory)
        result["common_seal_sha256"]=matched.hashfile(args.directory/"sealed.json")
        matched.ensure(result==json.loads((args.directory/"procedure-sealed.json").read_bytes()),"sealed E phase commitments changed")
        print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
