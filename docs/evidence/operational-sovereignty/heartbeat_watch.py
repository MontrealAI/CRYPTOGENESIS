"""Independently watch a local operational heartbeat without opening custody."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from time import monotonic_ns, sleep, time_ns
import json
import os

SECOND = 10**9
HEARTBEAT_LIMIT = 120
STARTUP_LIMIT = 600
FILE_LIMIT = 64 * 1024


def boot_pin():
    value = Path("/proc/sys/kernel/random/boot_id").read_bytes().strip()
    if len(value) != 36:
        raise ValueError("kernel boot identity unavailable")
    return sha256(b"sov.r12.real-clock.boot\x00" + value).hexdigest()


def observe(path, boot, monotonic, handler_boot):
    if boot != handler_boot:
        return "ORIGINAL_BOOT_UNAVAILABLE", None
    try:
        with path.open("rb") as record:
            raw = record.read(FILE_LIMIT + 1)
        if len(raw) > FILE_LIMIT:
            raise ValueError("heartbeat record exceeds the bound")
        row = json.loads(raw)
        stamped = row["monotonic_ns"]
        if type(stamped) is not int or stamped <= 0 or stamped > monotonic:
            raise ValueError("heartbeat lacks a valid monotonic observation")
    except (OSError, KeyError, ValueError, TypeError):
        return "HEARTBEAT_UNAVAILABLE", None
    state = row.get("status")
    age = (monotonic - stamped) // SECOND
    limit = STARTUP_LIMIT if state in ("VERIFYING_CERTIFIED_HISTORY", "PREWARMING_VALIDATORS") else HEARTBEAT_LIMIT
    if age > limit:
        return "HEARTBEAT_STALE", age
    if state == "CERTIFICATE_RETAINED_REPLAY_REQUIRED":
        return "CERTIFICATE_REPORTED_AWAITING_KEYLESS_REPLAY", age
    if state == "NOT_READY":
        return "READINESS_DEGRADED", age
    if state == "ELIGIBLE_WAITING_OPERATOR":
        return "DEADLINE_ELIGIBLE_PERMIT_UNAVAILABLE", age
    return "FRESH_" + str(state), age


def write(path, row):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(row, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--original-boot-pin", required=True)
    parser.add_argument("--stop-unix", type=int, required=True)
    args = parser.parse_args()
    directory = args.evidence
    previous = None
    while time_ns() // SECOND <= args.stop_unix:
        status, age = observe(directory / "HEALTH.json", args.original_boot_pin, monotonic_ns(), boot_pin())
        report = {"schema": "sovereign.r13.independent-heartbeat-watch.v1", "status": status,
                  "heartbeat_age_seconds": age, "wall_unix_ns": time_ns(), "monotonic_ns": monotonic_ns()}
        write(directory / "WATCH.json", report)
        if status != previous:
            with (directory / "WATCH-EVENTS.jsonl").open("a", encoding="utf-8") as events:
                events.write(json.dumps(report, sort_keys=True) + "\n")
                events.flush()
                os.fsync(events.fileno())
            print(status, flush=True)
            previous = status
        if status == "CERTIFICATE_REPORTED_AWAITING_KEYLESS_REPLAY":
            return
        sleep(15)
    write(directory / "WATCH.json", {"schema": "sovereign.r13.independent-heartbeat-watch.v1",
                                     "status": "OBSERVATION_WINDOW_CLOSED", "wall_unix_ns": time_ns()})


if __name__ == "__main__":
    main()
