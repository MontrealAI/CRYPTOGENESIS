"""Resume the previously authorized original valueless supervisor on its original boot."""

import argparse
from contextlib import ExitStack
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


BOOT = "99129c6e0c8bfc4e2eba757c3b0a9b7a534aeea6a05c33e9ffd1f990f43f07bd"
SCHEDULE = "08b23853ddfd3737d4fd12e659951f1f783007bc36ca1a597b306559684aa196"
EXPIRY = "cd9d43aa9e33edf2ca4a3a5131a8a2c971a61968db9ad62ed6eb592180da80ae"
PERMIT = "aad518092a2d25f9a940d0cb7045c17ab167c16b9b9e29200065c9e196ace284"
SOURCE = "70c7108b7dffb8efdaac259c203223412c7e3829"
CUTOFF = 1796506814
PROBE = "38ad9fc33b091a8859c0bd01557bd9ac9e2d6df395b400865371d68260a73c2d"
PROGRAMS = {
    "approval_supervisor.py": "795d0870400ecabcc38e306cd5465dcdfd05472010e3dd6be1e83c70ed6340be",
    "heartbeat_watch.py": "577ebd49203f5a666b57ab79953fca9952ce497fd5b0799a318913a7a73edfab",
    "watch_approval_replay.py": "250cb316257874057d7436ab24ff536859247440e3609eb2bfd5d59f501b6f70",
    "verify_approval.py": "446e49bef6637d6049dfbc3996c1cc2272588c72518a379cd844135ae0536e03",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned(path, expected, label):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 10_000_000, f"{label} unavailable")
    contents = path.read_bytes()
    require(sha256(contents).hexdigest() == expected, f"{label} digest differs")
    return contents


def check(args):
    label = Path("/proc/sys/kernel/random/boot_id").read_bytes().strip()
    require(sha256(b"sov.r12.real-clock.boot\x00" + label).hexdigest() == BOOT, "original boot unavailable")
    require(time.time() < CUTOFF + 3600, "approved operation window closed")
    directory = args.workspace / "r13/live-operations"
    runtime = directory / "runtime"
    history = args.workspace / "r12/real-clock/history"
    expiry = args.workspace / "r13/real-clock/H46-EXPIRY-PIN.json"
    for filename, digest in PROGRAMS.items():
        pinned(directory / filename, digest, filename)
    pinned(args.probe, PROBE, "exact readiness probe")
    pin = json.loads(pinned(expiry, EXPIRY, "independent expiry pin"))
    schedule = json.loads(pinned(history / "HOLD-SCHEDULE.json", SCHEDULE, "original unspent schedule"))
    pinned(args.operator / "r13-approval-permit.json", PERMIT, "original operator permit")
    require(pin["height"] == 46 and json.loads((history / "pins.json").read_bytes()) == pin,
            "original public head requires reconciliation")
    stage = schedule["stages"][1]
    require(stage["status"] == "scheduled" and stage["exclusive_cutoff_unix_seconds"] == CUTOFF
            and "attempted_at_unix_seconds" not in stage, "approval requires reconciliation")
    require(not (runtime / "APPROVAL-ATTEMPT-BOUNDARY.json").exists()
            and not (history / "HOLD-FINISH-APPROVAL.json").exists(), "prior approval requires reconciliation")
    head = subprocess.check_output(["git", "-C", str(args.source), "rev-parse", "HEAD"], text=True).strip()
    require(head == SOURCE, "original runtime revision differs")
    require(subprocess.run(["git", "-C", str(args.source), "diff", "--quiet", "HEAD", "--"]).returncode == 0,
            "original runtime contains tracked changes")
    descriptor = os.open(args.operator / "live-supervisor.lock", os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as fence:
        try:
            fcntl.flock(fence, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return None
        fcntl.flock(fence, fcntl.LOCK_UN)
    return directory, runtime, history, expiry


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def supervise(args, paths):
    directory, runtime, history, expiry = paths
    replay = runtime / "replay"
    environment = os.environ.copy()
    root = args.workspace
    environment["PYTHONPATH"] = os.pathsep.join(map(str, (args.source, root / "r12/journey",
                                                         root / "r12/real-clock", root / "r13/real-clock")))
    base = [sys.executable, "-u", "-B"]
    deadline = str(CUTOFF + 4500)
    with ExitStack() as stack:
        def start(filename, log, *options):
            stdout = stack.enter_context(log.open("ab"))
            process = subprocess.Popen(
                [*base, str(directory / filename), *map(str, options)], env=environment,
                stdout=stdout, stderr=subprocess.STDOUT,
            )
            stack.callback(stop, process)
            return process

        supervisor = start("approval_supervisor.py", runtime / "SUPERVISOR-RESUMED.log",
                           "--history", history, "--private-root", args.operator, "--evidence", runtime,
                           "--artifacts", args.operator / "application-artifacts.json", "--expiry-pin", expiry,
                           "--probe", args.probe, "--schedule-sha256", SCHEDULE)
        start("heartbeat_watch.py", runtime / "WATCH-RESUMED.log", "--evidence", runtime,
              "--original-boot-pin", BOOT, "--stop-unix", deadline)
        verifier = start("watch_approval_replay.py", runtime / "REPLAY-RESUMED.log", "--history", history,
                         "--operations", runtime, "--evidence", replay, "--verifier", directory / "verify_approval.py",
                         "--installed-python", sys.executable,
                         "--start-pin", root / "r12/real-clock/HOLD-START-PIN.json", "--expiry-pin", expiry,
                         "--verifier-sha256", PROGRAMS["verify_approval.py"], "--stop-unix", deadline)
        require(supervisor.wait() == 0, "qualified supervisor stopped; reconcile its journal before retrying")
        require(verifier.wait(timeout=1000) == 0, "independent replay watcher stopped")
        result = json.loads((replay / "REPLAY-WATCH.json").read_bytes())
        require(result["status"] == "PASS_KEYLESS_LIVE_APPROVAL_REPLAY", "terminal approval is not verified")
        print(result["status"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workspace", "source", "operator", "probe"):
        parser.add_argument("--" + name, type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--resume", action="store_true", help="start only if the original unspent fence is available")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("operator requested orderly stop"))
    try:
        paths = check(args)
        if paths is None:
            print("ORIGINAL_FENCE_HELD", flush=True)
        elif not args.resume:
            print("ORIGINAL_PRECONDITIONS_RETAINED", flush=True)
        else:
            supervise(args, paths)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(2, f"original approval blocked: {error}\n")


if __name__ == "__main__":
    main()
