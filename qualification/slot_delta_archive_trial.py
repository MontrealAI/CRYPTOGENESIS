"""Compare complete signed archive replay and durable slot recovery."""

from argparse import ArgumentParser
from dataclasses import replace, dataclass
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import perf_counter_ns, process_time_ns

from .slot_certified_trial import verify
from .slot_delta import changed_slots, scan_changes


@dataclass(frozen=True)
class ArchiveInputs:
    archive: Path
    checkpoint: Path
    output: Path
    worker: Path
    libcrypto: Path
    report_sha256: str
    maximum_words: int
    maximum_updates: int


def compare(inputs):
    inputs.output.mkdir(parents=True, exist_ok=False)
    arms = {"scan": scan_changes, "authenticated": changed_slots}
    timings = {name: [] for name in arms}
    expected = None
    for repetition in range(3):
        names = tuple(arms)
        if repetition % 2:
            names = tuple(reversed(names))
        for name in names:
            target = replace(inputs, output=inputs.output / f"{repetition + 1}-{name}")
            wall, cpu = perf_counter_ns(), process_time_ns()
            report = verify(target, delta=arms[name])
            cpu_elapsed, wall_elapsed = process_time_ns() - cpu, perf_counter_ns() - wall
            if expected is None:
                expected = report
            if expected != report:
                raise ValueError("full signed replay differs between delta methods")
            timings[name].append({"elapsed_ns": wall_elapsed, "cpu_ns": cpu_elapsed})

    raw = (json.dumps(expected, indent=2, sort_keys=True) + "\n").encode()
    (inputs.output / "recovered-receipt.json").write_bytes(raw)
    return {
        "schema": "sovereign.certified-slot-delta-archive-comparison.v1",
        "scope": "Native replay, durable writes and cold reopen, with an already downloaded archive.",
        "input_report_sha256": inputs.report_sha256,
        "checkpoint_pin_sha256": sha256(inputs.checkpoint.read_bytes()).hexdigest(),
        "recovered_receipt_sha256": sha256(raw).hexdigest(),
        "signed_operations": expected["signed_operations"],
        "certified_height": expected["source"]["height"],
        "terminal": expected["terminal"],
        "arms": {
            name: {
                "samples": rows,
                "median_elapsed_ns": median(row["elapsed_ns"] for row in rows),
                "median_cpu_ns": median(row["cpu_ns"] for row in rows),
            }
            for name, rows in timings.items()
        },
    }


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("archive", "checkpoint", "output", "worker", "libcrypto"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--maximum-words", required=True, type=int)
    parser.add_argument("--maximum-updates", required=True, type=int)
    print(json.dumps(compare(ArchiveInputs(**vars(parser.parse_args()))), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
