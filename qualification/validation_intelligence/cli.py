"""Verify an exact claim using caller-selected local evidence."""

from argparse import ArgumentParser
from pathlib import Path

from .engine import ContractError, evaluate, measure_artifact, read_document, render


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mission", type=Path, help="validation contract retained by the verifier")
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--evidence", type=Path, help="exact escrow evidence JSON")
    inputs.add_argument("--artifact", type=Path, help="measure a single file against the expected SHA-256")
    inputs.add_argument("--archive", type=Path, help="native TEST genesis and seals directory")
    parser.add_argument("--recover", type=Path, help="new directory for a verified keyless native observer")
    args = parser.parse_args(argv)
    if args.recover and not args.archive:
        parser.error("--recover requires --archive")
    try:
        mission = read_document(args.mission)
        kind = mission.get("claim", {}).get("kind") if type(mission) is dict and type(mission.get("claim")) is dict else None
        if args.archive:
            from .native import evaluate_native

            checked = evaluate_native(mission, args.archive, args.recover)
        else:
            if args.evidence and kind != "escrow-reconciliation":
                raise ContractError("--evidence is for escrow claims")
            if args.artifact and kind != "artifact-sha256":
                raise ContractError("--artifact is for artifact claims")
            evidence = (read_document(args.evidence) if args.evidence else
                        measure_artifact(args.artifact) if args.artifact else None)
            checked = evaluate(mission, evidence)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(render(checked))
    return {"PASS": 0, "FAIL": 1, "ABSTAIN": 3}[checked["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
