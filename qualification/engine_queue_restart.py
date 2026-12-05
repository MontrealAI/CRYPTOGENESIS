"""Operate the real valueless committee while a separate review worker restarts."""

from argparse import ArgumentParser
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys

from qualification import engine_queue


def decode(run):
    if run.returncode:
        raise RuntimeError(f"advisory worker refused ({run.returncode}): {run.stderr}")
    return json.loads(run.stdout.splitlines()[-1])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "review"))
    parser.add_argument("output", type=lambda value: Path(value).resolve())
    parser.add_argument("harness", type=lambda value: Path(value).resolve())
    args = parser.parse_args()
    path = args.output
    archive = Path(os.environ["R09_PUBLIC_HARNESS_ARCHIVE"]).resolve()
    driver = Path(__file__).with_name("engine_queue_journal.py")
    journal = path.parent / "live-review-journal"

    def command(*values):
        return [sys.executable, "-B", str(driver), str(journal), *map(str, values)]

    def call(*values):
        return decode(subprocess.run(command(*values), capture_output=True, text=True, timeout=18))

    if args.command == "review":
        request = call("intake", path, path / "funded-checkpoint.json")
        if request["phase"] != "queued":
            raise ValueError("the live review interruption requires a newly funded queue")
        job = command("work", path, archive)
        with subprocess.Popen(job, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as worker:
            ready, _, _ = select.select([worker.stdout], [], [], 12)
            if not ready:
                worker.kill()
                raise ValueError("the actual review process did not announce readiness")
            marker = json.loads(worker.stdout.readline())
            if marker.get("event") != "review-start":
                worker.kill()
                raise ValueError("the fresh review process did not start the committed work")
            worker.send_signal(signal.SIGKILL)
            rest, errors = worker.communicate(timeout=3)
            if worker.returncode != -signal.SIGKILL or rest or errors:
                raise ValueError("the controlled interruption did not stop an active reviewer")
        before = call("status")
        review = call("work", path, archive)
        after = call("status")
        repeated = call("work", path, archive)
        if (before["phase"], after["phase"], review["recovered_without_review"], repeated["recovered_without_review"]) != (
                "queued", "reviewed", False, True):
            raise ValueError("review was not safely resumed and recovered")
        if repeated | {"recovered_without_review": False} != review:
            raise ValueError("the reopened reviewer produced different result bytes")
        advisory = call("publish", path.parent / "live-advisory.json")
        engine_queue.write(path.parent / "LIVE-INTERRUPTION.json", {"funded": before["id"], "signal_exit": worker.returncode,
                           "interrupted_worker_pid": worker.pid, "before": before, "after": after, "advisory": advisory})
        print(json.dumps(review, sort_keys=True))
        return

    result = engine_queue.certify(path, args.harness, review_script=Path(__file__).resolve())
    observed = call("reconcile", path, path / "pins.json", archive)
    if (result["pins"], result["settled_test"], result["refunded_test"], result["unresolved_escrow_test"]) != (
            observed["pins"], observed["paid_test"], observed["refunded_test"], observed["unresolved_escrow_test"]):
        raise ValueError("durable and native reconciliation disagree")
    engine_queue.write(path.parent / "LIVE-NATIVE-RESULT.json", result)
    engine_queue.write(path.parent / "LIVE-READONLY-OBSERVATION.json", observed)
    print(json.dumps({"result": result, "observation": observed, "scope": "local live valueless validators"}, sort_keys=True))


if __name__ == "__main__":
    main()
