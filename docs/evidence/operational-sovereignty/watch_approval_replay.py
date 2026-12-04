"""Run installed-product verification once the original public terminal artifacts appear."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from time import sleep, time_ns
import json
import os
import subprocess

SECOND = 10**9


def durable(path, raw):
    temporary = path.with_suffix(".tmp")
    with temporary.open("wb") as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)


def status(path, primary, **fields):
    row = {"schema": "sovereign.r13.approval-replay-watch.v1", "status": primary,
           "observed_unix_ns": time_ns(), **fields}
    durable(path, (json.dumps(row, sort_keys=True) + "\n").encode())
    print(primary, flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    for field in ("history", "operations", "evidence", "verifier", "installed-python", "start-pin", "expiry-pin"):
        parser.add_argument("--" + field, required=True, type=Path)
    parser.add_argument("--verifier-sha256", required=True)
    parser.add_argument("--stop-unix", required=True, type=int)
    args = parser.parse_args()
    evidence = args.evidence.resolve()
    evidence.mkdir(mode=0o700, parents=True, exist_ok=True)
    latest = evidence / "REPLAY-WATCH.json"
    pinned_source = args.verifier.read_bytes()
    if sha256(pinned_source).hexdigest() != args.verifier_sha256:
        raise ValueError("independent verifier does not match reviewed bytes")
    verifier = evidence / "verify_approval.py"
    durable(verifier, pinned_source)
    status(latest, "WAITING_FOR_ORIGINAL_PUBLIC_APPROVAL")
    while time_ns() // SECOND <= args.stop_unix:
        terminal_pin = args.operations / "APPROVAL-TERMINAL-PIN.json"
        receipt = args.history / "HOLD-FINISH-APPROVAL.json"
        boundary = args.operations / "APPROVAL-ATTEMPT-BOUNDARY.json"
        if all(path.is_file() for path in (terminal_pin, receipt, boundary)):
            stage = json.loads((args.history / "HOLD-SCHEDULE.json").read_bytes())["stages"][1]
            if stage["status"] == "certificate_retained":
                independent_pin = evidence / "H47-INDEPENDENT-PIN.json"
                raw = terminal_pin.read_bytes()
                commitment = sha256(raw).hexdigest()
                durable(independent_pin, raw)
                status(latest, "VERIFYING_PUBLIC_APPROVAL", terminal_pin_sha256=commitment)
                command = [
                    str(args.installed_python), "-I", "-B", str(verifier), "--history", str(args.history),
                    "--start-pin", str(args.start_pin), "--expiry-pin", str(args.expiry_pin),
                    "--terminal-pin", str(independent_pin), "--terminal-sha256", commitment,
                    "--boundary", str(boundary),
                ]
                environment = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
                try:
                    result = subprocess.run(command, cwd=evidence, env=environment, capture_output=True, timeout=900)
                except subprocess.TimeoutExpired as error:
                    durable(evidence / "H47-VERIFIER.stderr", error.stderr or b"")
                    status(latest, "APPROVAL_REPLAY_TIMED_OUT", terminal_pin_sha256=commitment)
                    return
                durable(evidence / "H47-VERIFIER.stderr", result.stderr)
                try:
                    parsed = json.loads(result.stdout)
                except ValueError:
                    parsed = {}
                passed = (result.returncode == 0 and isinstance(parsed, dict)
                          and parsed.get("status") == "PASS_KEYLESS_LIVE_APPROVAL_REPLAY")
                if passed:
                    durable(evidence / "H47-INDEPENDENT-REPLAY.json", result.stdout)
                    status(latest, "PASS_KEYLESS_LIVE_APPROVAL_REPLAY", terminal_pin_sha256=commitment,
                           replay_sha256=sha256(result.stdout).hexdigest())
                else:
                    durable(evidence / "H47-VERIFIER-NO-GO.stdout", result.stdout)
                    status(latest, "APPROVAL_REPLAY_NO_GO", terminal_pin_sha256=commitment,
                           verifier_exit_code=result.returncode)
                return
        sleep(15)
    status(latest, "OBSERVATION_WINDOW_CLOSED_WITHOUT_TERMINAL_APPROVAL")


if __name__ == "__main__":
    main()
