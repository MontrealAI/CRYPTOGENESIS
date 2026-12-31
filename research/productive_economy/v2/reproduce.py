"""Offline verification only. Run from a trusted extraction of the complete edition."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
OLD = KIT / "product"
WORK = HERE / "work"
NATIVE = HERE / "native"
ARCHIVE = "8cd20b08843f7cb860387dc6d88e6ebb0c00e59cf84277520c4e6dc305560fde"
PAYMENT = "02aae6e49a0c24d172ea3406044d5892fc42715ed9bad71f26d0be9850ce03d5"
TERMS = "44426117544ca2aa06dd094b4cbdfa26416b50f16073f192d1dcb102e0414cd5"


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def python(folder, script, *args):
    print("+", folder.name, script, *args, file=sys.stderr, flush=True)
    env = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "PYTHONOPTIMIZE", "NODE_OPTIONS"):
        env.pop(name, None)
    result = subprocess.run([sys.executable, "-Bs", script, *args], cwd=folder, env=env, capture_output=True)
    if result.returncode:
        sys.stderr.buffer.write(result.stderr)
        result.check_returncode()
    return result.stdout


def comparable(x):
    if isinstance(x, dict):
        return {k: comparable(v) for k, v in x.items() if not k.endswith("_ns")}
    if isinstance(x, list):
        return [comparable(v) for v in x]
    return x


def compare(data, reference, *, timings=False):
    actual, expected = json.loads(data), json.loads(reference.read_bytes())
    if timings:
        actual, expected = comparable(actual), comparable(expected)
    need(actual == expected, f"mismatch against {reference}")
    return actual


def original():
    need((OLD / "run").is_dir() and (OLD / "public").is_dir(), "use the complete offline edition")
    restored = json.loads(python(OLD, "operate.py", "restore"))
    need(restored == dict(stage="restore", public_files=31, height=42), "original inputs")
    python(OLD, "test_review.py")
    python(OLD, "operate.py", "inspect")
    python(OLD, "operate.py", "replay")
    python(OLD, "operate.py", "study")
    connected = KIT / "connected014"
    need(connected.is_dir(), "use the complete edition including connected014")
    compare(python(OLD, "replay_flywheel.py", connected), OLD / "connected014-replay.json")
    return {"height": 42, "public_files": 31, "connected014": "PASS"}


def successor():
    report = compare(python(NATIVE, "run.py", "replay"), NATIVE / "replayed.json")
    need(report["status"] == "PASS" and report["negative_payment_tests"] == 3, "native replay")
    tx = json.loads(python(NATIVE, "run.py", "lookup", "--transaction", PAYMENT))
    need(tx == report["settlements"][-1] and tx["original"] == PAYMENT
         and tx["height"] == 56 and tx["amount"] == 3500, "original C settlement")
    return {"height": 56, "lookup": tx, "negative_payment_tests": 3}


def recovery():
    archive = NATIVE / "Native-TEST-56.zip"
    need(hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE, "wrong 56-block archive")
    with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(archive) as z:
        root = Path(directory)
        audit = root / "audit"
        audit.mkdir()
        shutil.copyfile(HERE / "audit/browser_inputs.py", audit / "browser_inputs.py")
        (root / "work").mkdir()
        shutil.copyfile(WORK / "terms.json", root / "work/terms.json")
        for name in "ABC":
            shutil.copytree(WORK / "inputs" / name, root / "work/inputs" / name)
            packet = root / "native/run" / name / "repair.bin"
            packet.parent.mkdir(parents=True)
            packet.write_bytes(z.read(f"run/{name}/repair.bin"))
        data = python(audit, "browser_inputs.py", "ABC")
        node = ["node", "allpairs.cjs"]
        env = {k: v for k, v in os.environ.items() if k not in ("NODE_OPTIONS", "NODE_PATH")}
        out = subprocess.check_output(node, cwd=HERE / "audit", input=data, env=env)
        stats = compare(out, HERE / "audit/independent.json")
        return {k: sum(row[k] for row in stats.values()) for k in ("pairs", "refusals")}


def work():
    batches = json.loads((WORK / "terms.json").read_bytes())["batches"]
    batches["E"] = json.loads((WORK / "next-terms.json").read_bytes())["batch"]
    for code, files in batches.items():
        for name, meta in files.items():
            raw = (WORK / "inputs" / code / name).read_bytes()
            need(len(raw) == meta["bytes"] and hashlib.sha256(raw).hexdigest() == meta["sha256"]
                 and raw == (KIT / meta["origin"]).read_bytes(), f"changed input {code}/{name}")
    python(WORK, "benchmark.py", "--verify")
    for script, args, output in [
        ("alternative.py", ["compare"], "challenger.json"),
        ("next.py", [], "next.json"),
        ("e_cost.py", [], "e_timings.json"),
        ("choose.py", [], "cost.json"),
    ]:
        compare(python(WORK, script, *args), WORK / output, timings=script != "choose.py")
    return {"batches": sorted(batches), "original_inputs": sum(map(len, batches.values())),
            "timings": "host dependent"}


def economy():
    path = HERE / "economy"
    for script in ("dispatch", "preflight", "audit", "strategy", "stress", "test_lead"):
        python(path, f"{script}.py")
    decision = compare(python(path, "lead.py", "prices.json", "intake.json", "--terms-sha256", TERMS),
                       path / "decision.json")
    need(decision["amount_authorized"] == 0 and decision["signed"] is False, "screen must be advisory")
    return {"authority": 0, "scope": "synthetic scenarios"}


def accounting():
    python(KIT, "v2/crosscheck/readback.py")
    return {"scope": "separate accounting reconstruction"}


def main():
    groups = dict(successor=successor, original=original, work=work, economy=economy, recovery=recovery,
                  accounting=accounting)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--only", choices=list(groups), help="verify just this group")
    cli.add_argument("--jobs", choices=range(1, len(groups) + 1), default=1, type=int, help="parallel groups (default 1)")
    args = cli.parse_args()
    if args.only:
        groups = {args.only: groups[args.only]}
    results = {}
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = {key: pool.submit(task) for key, task in groups.items()}
        for name, task in pending.items():
            try:
                results[name] = {"status": "PASS", **task.result()}
            except Exception as exc:
                results[name] = {"status": "FAIL", "reason": str(exc)}
    success = all(r["status"] == "PASS" for r in results.values())
    print(json.dumps({"status": "PASS" if success else "FAIL", "checked": results}, indent=2))
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
