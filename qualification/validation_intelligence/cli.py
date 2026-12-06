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
    inputs.add_argument("--discovery-journal", type=Path, help="signed discovery registry SQLite archive")
    parser.add_argument("--discovery-trust", type=Path, help="independently retained discovery policy and checkpoint")
    parser.add_argument("--query", type=Path, help="exact discovery query and dependency calls")
    parser.add_argument("--batch", action="store_true", help="verify a JSON array of contracts sharing one native checkpoint")
    parser.add_argument("--successors", action="store_true", help="verify exact checkpoints across one certified suffix")
    parser.add_argument("--checkpoint", type=Path, help="portable witness bundle and state pages")
    parser.add_argument("--witness-trust", type=Path, help="independently retained witness policy and exact starting head")
    parser.add_argument("--as-of", type=int, help="verify a portable checkpoint historically at this Unix time")
    parser.add_argument("--recover", type=Path, help="new directory for a verified keyless native observer")
    args = parser.parse_args(argv)
    if args.recover and not args.archive:
        parser.error("--recover requires --archive")
    if args.batch and (not args.archive or args.recover):
        parser.error("--batch requires --archive and verifies without restoring a store")
    if args.successors and (not args.archive or args.recover or args.batch):
        parser.error("--successors requires --archive and is separate from --batch and --recover")
    if (args.checkpoint or args.witness_trust or args.as_of is not None) and not args.successors:
        parser.error("portable checkpoint options require --successors")
    if len({bool(args.discovery_journal), bool(args.discovery_trust), bool(args.query)}) != 1:
        parser.error("supply the discovery journal, independent trust and query together")
    try:
        mission = read_document(args.mission)
        kind = mission.get("claim", {}).get("kind") if type(mission) is dict and type(mission.get("claim")) is dict else None
        if args.successors:
            from .incremental import verify_successors

            trust = read_document(args.witness_trust) if args.witness_trust else None
            checked = verify_successors(mission, args.archive, checkpoint=args.checkpoint, trust=trust, as_of=args.as_of)
        elif args.archive:
            from .native import evaluate_native, evaluate_native_batch

            checked = (evaluate_native_batch(mission, args.archive) if args.batch else
                       evaluate_native(mission, args.archive, args.recover))
        elif args.discovery_journal:
            from .discovery import evaluate_registered

            checked = evaluate_registered(mission, args.discovery_journal, read_document(args.discovery_trust),
                                          read_document(args.query))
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
    rows = checked["receipts"] if args.successors else checked if args.batch else [checked]
    statuses = {row["status"] for row in rows}
    if "FAIL" in statuses:
        return 1
    return 3 if "ABSTAIN" in statuses else 0


if __name__ == "__main__":
    raise SystemExit(main())
