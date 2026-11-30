"""Run and replay an independent GENESIS network for each retirement family."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .archive import verify_archive
from .crypto import ALGORITHMS
from .demo import run_demo
from .wallet import read_json, write_json

FAMILIES = tuple(sorted({spec.family for spec in ALGORITHMS.values()}))


def verify(directory):
    observations = []
    for family in FAMILIES:
        public = Path(directory) / family / "public"
        report = read_json(public / "report.json")
        checkpoint = read_json(public / "checkpoint.json")
        ledger = verify_archive(public / "ledger.jsonl", checkpoint=checkpoint)
        expected = report["network"]
        if (
            report["status"] != "passed" or ledger.state["retired_families"] != [family]
            or ledger.tip != expected["final_tip"] or ledger.height != expected["final_height"]
            or {name: record["balance"] for name, record in ledger.state["accounts"].items()} != expected["balances"]
        ):
            raise ValueError(f"public archive for {family} does not match the report")
        observations.append({
            "retired_family": family, "chain_id": ledger.chain_id, "height": ledger.height,
            "final_tip": ledger.tip, "retirement_mode": ledger.genesis.get("retirement_rule", "legacy"),
            "live_checks": sum(item["passed"] for item in report["checks"]),
            "lab_checks": len(report["forgery_lab"]["cases"]),
        })
    return {"status": "passed", "scenarios": observations, "qualified_replacement": False}


def run(directory):
    directory.mkdir(parents=True, mode=0o700, exist_ok=False)
    for family in FAMILIES:
        run_demo(directory / family, retired_family=family)
    report = verify(directory)
    write_json(directory / "public-summary.json", report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    print(json.dumps(verify(args.directory) if args.verify_only else run(args.directory), indent=2))


if __name__ == "__main__":
    main()
