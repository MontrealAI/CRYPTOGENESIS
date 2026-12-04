"""Prepare and operate matched, sealed-input constructors with isolated Linux tool execution."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import sysconfig
import tempfile
import time
import fcntl

SCHEMA = "civilization.matched-constructor.v1"
SECONDS = 1800
MEMORY = 1 << 30
FUND0 = "ab1c97600b627f30bd305be8a59cd71e77132ed212092dd12f0b656990489131"
COMMON = {
    "DIRECT-TASK.md": "983aa20cbf53fe31381cd184df4b6bac1e03dbf5c7170968513218c3125c3c88",
    "example.json": "1cc6d891d4182580c9ab6857ca2864972332b9ad3a4c1594f2efba80c07dae2e",
    "training-sources.json": "d1f787dd5f85354761021b2de214d577a31676388d5526e7c5c656d5fd9c7ba8",
    "training-objects.zip": "a34fcc342dfa12323dfe0141c2d84df76f81f68cc52e6fa71eca06f9a9411088",
}
PACKAGES = ("numpy", "numpy.libs", "scipy", "scipy.libs", "zstandard")


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return sha256(data).hexdigest()


def hashfile(path):
    with Path(path).open("rb") as stream:
        return sha256_stream(stream)


def sha256_stream(stream):
    checksum = sha256()
    for block in iter(lambda: stream.read(1 << 20), b""):
        checksum.update(block)
    return checksum.hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def ensure(test, message):
    if not test:
        raise ValueError(message)


def pinned(path, expected):
    ensure(isinstance(expected, str) and re.fullmatch(r"[0-9a-f]{64}", expected), "invalid external SHA-256")
    ensure(path.is_file() and not path.is_symlink() and hashfile(path) == expected, f"external pin mismatch for {path.name}")
    return {"bytes": path.stat().st_size, "sha256": expected}


def linux_command(work, inputs, command):
    runtime = Path(sys.base_prefix)
    packages = Path(sysconfig.get_path("purelib"))
    ensure(sys.version_info[:2] == (3, 12) and runtime.is_absolute(), "Python 3.12 runtime required")
    cpus = os.sched_getaffinity(0)
    argv = [
        "unshare", "--user", "--map-root-user", "--net", "--",
        "bwrap", "--unshare-pid", "--unshare-ipc", "--unshare-uts", "--die-with-parent", "--new-session",
        "--hostname", "constructor", "--clearenv", "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin",
        "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--ro-bind", str(runtime), str(runtime),
        "--tmpfs", str(packages), "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
        "--ro-bind", str(inputs), "/inputs", "--bind", str(work), "/work", "--chdir", "/work",
    ]
    for package in PACKAGES:
        item = packages / package
        ensure(item.is_dir(), f"missing installed scientific provider {package}")
        argv.extend(["--ro-bind", str(item), str(item)])
    for k, v in {
        "PATH": f"{runtime}/bin:/usr/bin:/bin", "HOME": "/tmp", "LC_ALL": "C.UTF-8", "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0", "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "HIGHS_THREADS": "1",
    }.items():
        argv.extend(["--setenv", k, v])
    return [*argv, "--", "taskset", "-c", str(min(cpus)), "prlimit", f"--as={MEMORY}", "--core=0", "--", *command]


def stage(args):
    target = args.target.absolute()
    ensure(not target.exists(), "a historical pair directory cannot be overwritten")
    pins = {
        "sale": pinned(args.sale_receipt, args.sale_sha256),
        "funding": pinned(args.funded_receipt, args.funded_sha256),
    }
    archived = pinned(args.retained_asset, args.retained_sha256)
    ensure(len({args.sale_sha256, args.funded_sha256, args.retained_sha256, FUND0}) == 4,
           "distinct successor funding, sale and retained asset commitments required")
    common = {n: pinned(args.public / n, checksum) for n, checksum in COMMON.items()}
    prompt = Path(__file__).with_name("CONSTRUCT.md")
    common["CONSTRUCT.md"] = {"sha256": hashfile(prompt), "bytes": prompt.stat().st_size}
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as staging:
        root = Path(staging) / "pair"
        root.mkdir()
        for name in ("C", "D"):
            lab = root / name
            inputs = lab / "inputs"
            (inputs / "retained").mkdir(parents=True)
            (lab / "work").mkdir()
            for filename in COMMON:
                shutil.copyfile(args.public / filename, inputs / filename)
            shutil.copyfile(prompt, inputs / "CONSTRUCT.md")
            if name == "D":
                shutil.copyfile(args.retained_asset, inputs / "retained" / "parent.asset")
            write_json(lab / "policy.json", {"schema": SCHEMA, "arm": name, "gate": pins, "public": common,
                "retained": archived if name == "D" else None, "constructor_source_sha256": hashfile(Path(__file__)),
                "started": None, "limit_seconds": SECONDS, "case_limit_seconds": 30, "address_space": MEMORY,
                "model_token_ceiling": 250000, "provider_billed_tokens_observed": None})
        write_json(root / "pair.json", {"schema": SCHEMA, "gate": pins, "public": common, "retained_asset": archived,
            "prepared": utc(), "scope": "Coordinator independently validates native sale/funding semantics and retrieval authority before enrolling these byte commitments."})
        os.rename(root, target)
    print(target / "pair.json")


def check_inputs(lab, policy):
    expect = set(policy["public"])
    if policy["retained"]:
        expect.add("retained/parent.asset")
    inputs = lab / "inputs"
    files = {p.relative_to(inputs).as_posix() for p in inputs.rglob("*") if p.is_file() or p.is_symlink()}
    ensure(files == expect, "constructor input roster changed")
    for name, entry in policy["public"].items():
        pinned(inputs / name, entry["sha256"])
    if policy["retained"]:
        pinned(inputs / "retained" / "parent.asset", policy["retained"]["sha256"])
    ensure(hashfile(Path(__file__)) == policy["constructor_source_sha256"], "constructor driver changed")


def begin(lab):
    with (lab / "active.lock").open("w") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        clock = lab / "clock.json"
        ensure(not clock.exists() and not (lab / "sealed.json").exists(), "start is already committed")
        policy = json.loads((lab / "policy.json").read_bytes())
        check_inputs(lab, policy)
        write_json(clock, {"utc": utc(), "monotonic_ns": time.monotonic_ns(),
                           "linux_boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip()})
        print(clock.read_text().strip())


def clock_state(lab, policy):
    clock = lab / "clock.json"
    ensure(clock.is_file(), "coordinator must start the clock before assigning the fresh constructor")
    start = json.loads(clock.read_text())
    ensure(start["linux_boot_id"] == Path("/proc/sys/kernel/random/boot_id").read_text().strip(), "constructor host clock changed")
    remaining = policy["limit_seconds"] - (time.monotonic_ns() - start["monotonic_ns"]) / 1e9
    ensure(remaining > 0, "constructor allowance expired")
    return start, remaining


def operate(lab, command):
    lab = lab.resolve()
    ensure(command and not (lab / "sealed.json").exists(), "command absent or construction already sealed")
    policy = json.loads((lab / "policy.json").read_bytes())
    with (lab / "active.lock").open("w") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        ensure(not (lab / "sealed.json").exists(), "construction already sealed")
        check_inputs(lab, policy)
        start, remaining = clock_state(lab, policy)
        begin = time.monotonic_ns()
        iso = utc()
        argv = linux_command(lab / "work", lab / "inputs", command)
        process = subprocess.Popen(argv, start_new_session=True)
        timed_out = False
        while True:
            pid, status, usage = os.wait4(process.pid, os.WNOHANG)
            if pid:
                break
            if time.monotonic_ns() - begin > remaining * 1e9:
                timed_out = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                _, status, usage = os.wait4(process.pid, 0)
                break
            time.sleep(0.01)
        code = os.waitstatus_to_exitcode(status)
        process.returncode = code
        event = {"started": iso, "finished": utc(), "clock_started": start["utc"], "argv_sha256": digest(json.dumps(command).encode()),
                 "program": Path(command[0]).name, "returncode": code, "deadline_exceeded": timed_out,
                 "wall_ns": time.monotonic_ns() - begin, "cpu_user_s": usage.ru_utime, "cpu_system_s": usage.ru_stime,
                 "peak_rss_kib_linux": usage.ru_maxrss, "filesystem_input_blocks": usage.ru_inblock,
                 "filesystem_output_blocks": usage.ru_oublock}
        with (lab / "commands.ndjson").open("a") as log:
            log.write(json.dumps(event, sort_keys=True) + "\n")
        return 124 if timed_out else code if code >= 0 else 128-code


def seal(lab):
    lab = lab.resolve()
    with (lab / "active.lock").open("w") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        ensure(not (lab / "sealed.json").exists(), "existing seal is immutable")
        policy = json.loads((lab / "policy.json").read_bytes())
        check_inputs(lab, policy)
        ensure((lab / "clock.json").is_file() and (lab / "commands.ndjson").is_file(), "construction must have run")
        started, remaining = clock_state(lab, policy)
        root = lab / "work"
        for name in ("solution.py", "decisions.md"):
            item = root / name
            ensure(item.is_file() and not item.is_symlink() and item.stat().st_size, f"missing regular {name}")
        objects = {}
        for path in sorted(root.rglob("*")):
            ensure(not path.is_symlink() and (path.is_file() or path.is_dir()), "nonregular construction output")
            if path.is_file():
                objects[path.relative_to(root).as_posix()] = {"bytes": path.stat().st_size, "sha256": hashfile(path)}
        events = [json.loads(s) for s in (lab / "commands.ndjson").read_text().splitlines()]
        result = {"schema": SCHEMA, "arm": policy["arm"], "policy_sha256": hashfile(lab / "policy.json"),
                  "gate": policy["gate"], "public": policy["public"], "retained": policy["retained"],
                  "started": started["utc"], "sealed": utc(), "active_elapsed_seconds": SECONDS - remaining,
                  "monitored_child_user_plus_system_s": sum(e["cpu_user_s"] + e["cpu_system_s"] for e in events),
                  "maximum_child_rss_kib_linux": max(e["peak_rss_kib_linux"] for e in events),
                  "commands": len(events), "failed_commands": sum(e["returncode"] != 0 for e in events),
                  "command_log_sha256": hashfile(lab / "commands.ndjson"), "outputs": objects,
                  "provider_tokens_or_invoice": None, "provider_scope": "External model/provider metering and outside-process agent adherence require separate observation."}
        write_json(lab / "sealed.json", result)
        print(json.dumps({"arm": policy["arm"], "sealed_sha256": hashfile(lab / "sealed.json"), "source": objects["solution.py"]}))


def verify(lab):
    policy = json.loads((lab / "policy.json").read_bytes())
    check_inputs(lab, policy)
    registered = json.loads((lab / "sealed.json").read_bytes())
    ensure(hashfile(lab / "policy.json") == registered["policy_sha256"] and policy["arm"] == registered["arm"],
           "sealed constructor policy mismatch")
    ensure(hashfile(lab / "commands.ndjson") == registered["command_log_sha256"], "constructor log mismatch")
    root = lab / "work"
    files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() or p.is_symlink()}
    ensure(files == set(registered["outputs"]), "sealed output roster mismatch")
    for name, expected in registered["outputs"].items():
        ensure(pinned(root / name, expected["sha256"]) == expected, f"sealed length mismatch for {name}")
    print(json.dumps({"arm": policy["arm"], "verified_sha256": hashfile(lab / "sealed.json"),
                      "runtime_files": len(files)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    prep = sub.add_parser("prepare-pair")
    prep.add_argument("--public", type=Path, required=True)
    prep.add_argument("--target", type=Path, required=True)
    for purpose in ("sale", "funded", "retained"):
        prep.add_argument("--" + purpose + ("-asset" if purpose == "retained" else "-receipt"), type=Path, required=True)
        prep.add_argument("--" + purpose + "-sha256", required=True)
    run = sub.add_parser("run")
    run.add_argument("lab", type=Path)
    run.add_argument("command", nargs=argparse.REMAINDER)
    for name in ("begin", "seal", "verify"):
        control = sub.add_parser(name)
        control.add_argument("lab", type=Path)
    args = parser.parse_args()
    if args.action == "prepare-pair":
        stage(args)
    elif args.action == "begin":
        begin(args.lab)
    elif args.action == "seal":
        seal(args.lab)
    elif args.action == "verify":
        verify(args.lab)
    else:
        command = args.command[1:] if args.command[:1] == ["--"] else args.command
        return operate(args.lab, command)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
