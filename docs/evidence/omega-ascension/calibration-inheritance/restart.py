"""Reconstruct an approved successor from retained files in a fresh process."""

from argparse import ArgumentParser
import json
import os
from pathlib import Path

from qualification import calibration_inheritance as inh, calibration_inheritance_study as study
from qualification import successor_observations as obs


def stage(sources, directory):
    records, catalog, catalog_pin = study.read_catalogue(sources, "initial")
    raw = study.fetch(records)
    previous, active, work = inh.rollover(catalog, catalog_pin, raw)
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "initial.snapshot").write_bytes(previous)
    for name, cap in active.items():
        (directory / f"{name}.cache").write_bytes(cap.retained())
    return {"initial_snapshot_sha256": obs.digest(previous), "stage_pid": os.getpid(), "work": work}


def restore(sources, directory, previous_pin, expected_successor_pin):
    previous = (directory / "initial.snapshot").read_bytes()
    trusted = inh.snapshot(previous, previous_pin)
    records, catalog, catalog_pin = study.read_catalogue(sources, "successor")
    changes = {name: row for name, row in records.items()
               if trusted["sources"].get(name, {}).get("source_sha256") != row["sha256"]}
    retained = {name: inh.Capability.restore((directory / f"{name}.cache").read_bytes(), name,
                                             trusted["sources"][name])
                for name in records if name not in changes}
    raw = study.fetch(changes)
    successor, _, work = inh.rollover(catalog, catalog_pin, raw, previous=previous,
                                       previous_pin=previous_pin, retained=retained)
    if obs.digest(successor) != expected_successor_pin:
        raise ValueError("fresh-process successor differs from the full-source calibration receipt")
    return {"successor_snapshot_sha256": obs.digest(successor), "restored_pid": os.getpid(),
            "raw_source_files_read": sorted(changes), "work": work}


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("stage", "restore"))
    cli.add_argument("--sources", type=Path, required=True)
    cli.add_argument("--directory", type=Path, required=True)
    cli.add_argument("--initial-pin")
    cli.add_argument("--successor-pin")
    args = cli.parse_args()
    if args.action == "stage":
        result = stage(args.sources, args.directory)
    else:
        if not args.initial_pin or not args.successor_pin:
            cli.error("restore requires both independently supplied snapshot pins")
        result = restore(args.sources, args.directory, args.initial_pin, args.successor_pin)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
