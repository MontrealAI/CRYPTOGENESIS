"""Command line entry points. All mutating key use is explicitly requested."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import secrets
import sys
import time

from .reader_identity import READER_VERSION


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def parser():
    root = argparse.ArgumentParser(prog="cryptogenesis", description="CRYPTOGENESIS OMEGA experimental reference system")
    root.add_argument("--version", action="version", version=f"%(prog)s {READER_VERSION}")
    commands = root.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="exercise real cryptography and show supported algorithms")
    commands.add_parser("modelcheck", help="exhaustively check the bounded authorization and quorum model")
    for command in ("init", "demo", "status", "network", "node", "transfer", "retire", "rotate", "submit", "resume", "dashboard"):
        item = commands.add_parser(command)
        item.add_argument("--directory", type=Path, required=True)
        if command == "init":
            item.add_argument("--pq-only", action="store_true",
                              help="require ML-DSA and SLH-DSA from genesis on a valueless testnet")
        elif command == "network":
            item.add_argument("--base-port", type=int, default=8761)
        elif command == "node":
            item.add_argument("--validator", required=True)
            item.add_argument("--port", type=int, default=8761)
        elif command == "dashboard":
            item.add_argument("--port", type=int, default=8787)
            item.add_argument("--checkpoint", type=Path, help="separately trusted history checkpoint")
        elif command == "transfer":
            item.add_argument("--sender", required=True)
            item.add_argument("--recipient", required=True)
            item.add_argument("--amount", type=int, required=True)
        elif command == "retire":
            item.add_argument("--family", choices=("elliptic-curve", "lattice", "hash-based"), required=True)
        elif command == "rotate":
            item.add_argument("--account", required=True)
        elif command == "submit":
            item.add_argument("--transaction", type=Path, required=True)
        elif command == "resume":
            item.add_argument("--pending", type=Path, required=True)
    verify = commands.add_parser("verify", help="replay a public archive and optional external trust anchors")
    verify.add_argument("archive", type=Path)
    verify.add_argument("--expected-chain-id")
    verify.add_argument("--expected-tip")
    verify.add_argument("--snapshot", nargs=3, metavar=("SHA256", "BYTES", "HEIGHT"),
                        help="independently approved exact snapshot and resource limits")
    recover = commands.add_parser("recover-test", help="verify and restore historical TEST evidence")
    recover.add_argument("profile", choices=("transfers", "seals"))
    recover.add_argument("source", type=Path)
    recover.add_argument("--manifest", type=Path, required=True)
    recover.add_argument("--sha256", required=True, help="externally trusted manifest digest")
    recover.add_argument("--expect-unsettled", metavar="ENVELOPE_SHA256",
                         help="v1 only, require the pinned deferred envelope to be absent from this prefix")
    mode = recover.add_mutually_exclusive_group(required=True)
    mode.add_argument("--restore", type=Path, help="new private destination")
    mode.add_argument("--cold", action="store_true", help="replay the verified directory")
    verify.add_argument("--checkpoint", type=Path, help="independently trusted recent checkpoint, not untrusted archive metadata")
    research = commands.add_parser("research", help="create and evaluate bounded advisory research proposals")
    research_commands = research.add_subparsers(dest="research_command", required=True)
    research_commands.add_parser("template")
    for command in ("create", "evaluate", "list", "export"):
        item = research_commands.add_parser(command)
        item.add_argument("--journal", type=Path, required=True)
        if command == "create":
            item.add_argument("--proposal", type=Path, required=True)
        if command in ("evaluate", "export"):
            item.add_argument("--proposal-id", required=True)
        if command == "evaluate":
            item.add_argument("--evidence", type=Path, required=True)
    return root


def research_command(args):
    from .research import ResearchJournal, strict_json_loads
    if args.research_command == "template":
        return {"schema": "cryptogenesis.research.proposal.v1", "title": "REPLACE: candidate name",
                "hypothesis": "REPLACE: falsifiable improvement claim", "baseline_rationale": "REPLACE: strongest complete comparison",
                "baseline": {"artifact_sha256": "REPLACE_WITH_MEASURED_ARTIFACT_DIGEST", "security_policy_sha256": "REPLACE_WITH_POLICY_DIGEST"},
                "candidate": {"artifact_sha256": "REPLACE_WITH_CANDIDATE_DIGEST", "security_policy_sha256": "REPLACE_WITH_SAME_POLICY_DIGEST"},
                "workload_sha256": "REPLACE_WITH_WORKLOAD_DIGEST",
                "acceptance": {"objective": {"metric": "latency_us", "direction": "lower", "min_improvement_bps": 500},
                               "guardrails": [{"metric": "memory_bytes", "direction": "lower", "max_regression_bps": 0}],
                               "required_security_cases": ["tampered_signature_rejected", "replay_rejected"]}}
    journal = ResearchJournal(args.journal)
    if args.research_command == "create":
        return journal.create(strict_json_loads(args.proposal.read_bytes()))
    if args.research_command == "evaluate":
        return journal.evaluate(args.proposal_id, strict_json_loads(args.evidence.read_bytes()))
    if args.research_command == "export":
        return journal.export_proposal(args.proposal_id)
    return journal.inspect()


def anchor_status(ledger, *, expected_chain_id=None, expected_tip=None, checkpoint=None):
    """Describe checks performed; provenance and freshness are operator decisions."""
    height = checkpoint["height"] if checkpoint is not None else None
    return {"supplied_anchor_checked": any(value is not None for value in (expected_chain_id, expected_tip, checkpoint)),
            "history_anchor_checked": ledger.height > 0 and (expected_tip is not None or (height is not None and height > 0)),
            "checkpoint_height": height, "terminal_tip_checked": expected_tip is not None,
            "anchor_freshness_verified": False}


def load_dashboard_snapshot(directory, checkpoint=None):
    """Replay history, pin local genesis when present, and reconcile report state."""
    from .archive import verify_archive
    from .ledger import Ledger
    from .node import NodeError
    from .wallet import read_json
    directory = Path(directory)
    archive = directory / "public" / "ledger.jsonl"
    report = read_json(directory / "public" / "report.json")
    if (type(report) is not dict or report.get("schema") != "cryptogenesis.delivery-report.v1"
            or type(report.get("network")) is not dict):
        raise NodeError("dashboard requires a delivery report")
    network = report["network"]
    local_genesis = directory / "genesis.json"
    chain_id = Ledger(read_json(local_genesis)).chain_id if local_genesis.exists() else None
    ledger = verify_archive(archive, expected_chain_id=chain_id, checkpoint=checkpoint)
    expected = {"chain_id": ledger.chain_id, "final_tip": ledger.tip, "final_height": ledger.height,
                "balances": {name: account["balance"] for name, account in ledger.state["accounts"].items()},
                "retired_families": ledger.state["retired_families"], "validator_processes": 4, "certificate_quorum": 3}
    from .codec import canonical
    if any(key not in network or canonical(network[key]) != canonical(value) for key, value in expected.items()):
        raise NodeError("delivery report does not match the verified archive")
    trust = anchor_status(ledger, expected_chain_id=chain_id, checkpoint=checkpoint)
    trust.update(local_genesis_checked=chain_id is not None, report_matches_archive=True)
    return ledger, report, trust


def dashboard(directory, port, checkpoint=None):
    from .codec import loads
    from .node import NodeError, ResearchServer
    archive = directory / "public" / "ledger.jsonl"
    ledger, report, trust = load_dashboard_snapshot(directory, checkpoint)

    class View:
        def __init__(self):
            self.ledger = ledger

        def status(self):
            return {"version": READER_VERSION, "chain_id": ledger.chain_id, "height": ledger.height,
                    "tip": ledger.tip, "validator": "verified archive", "state": ledger.state,
                    "mode": "read-only experimental evidence", "trust": trust}

        def export(self):
            raise ValueError("use the bounded public archive on disk")

        def block(self, height):
            with archive.open("rb") as stream:
                next(stream)
                for index, line in enumerate(stream, 1):
                    if index == height and height <= ledger.height:
                        return loads(line)
            raise NodeError("unknown block")

    server = ResearchServer(("127.0.0.1", port), View(), secrets.token_urlsafe(32), report, read_only=True)
    print(f"Read-only dashboard: http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "doctor":
            from .crypto import OpenSSLCrypto
            result = OpenSSLCrypto().doctor()
        elif args.command == "modelcheck":
            from .modelcheck import run_modelcheck
            result = run_modelcheck()
        elif args.command == "research":
            result = research_command(args)
        elif args.command == "recover-test":
            from .test_recovery import recover
            result, _ = recover(args.profile, args.source, args.manifest, args.sha256,
                                restore=args.restore, cold=args.cold, expect_unsettled=args.expect_unsettled)
        elif args.command == "verify":
            from .archive import ArchivePin, verify_archive
            from .wallet import read_json
            checkpoint = read_json(args.checkpoint) if args.checkpoint else None
            ledger = verify_archive(args.archive, expected_chain_id=args.expected_chain_id,
                expected_tip=args.expected_tip, checkpoint=checkpoint,
                snapshot=ArchivePin.parse(args.snapshot) if args.snapshot else None)
            result = {"verified": True, "chain_id": ledger.chain_id, "height": ledger.height, "tip": ledger.tip,
                      **anchor_status(ledger, expected_chain_id=args.expected_chain_id,
                                      expected_tip=args.expected_tip, checkpoint=checkpoint)}
            if "launch_profile" in ledger.genesis:
                result["launch_profile"] = ledger.genesis["launch_profile"]
                result["active_algorithms"] = list(ledger.active_algorithms)
        elif args.command == "init":
            from .network import initialize
            result = {"chain_id": initialize(args.directory, pq_only=args.pq_only),
                      "directory": str(args.directory), "status": "initialized"}
            if args.pq_only:
                from .ledger import PQ_ONLY_LAUNCH_PROFILE
                result["launch_profile"] = PQ_ONLY_LAUNCH_PROFILE
        elif args.command == "demo":
            from .demo import run_demo
            result = run_demo(args.directory)
        elif args.command == "network":
            from .network import LocalNetwork
            if not 1 <= args.base_port <= 65532:
                raise ValueError("base port must be in 1..65532")
            with LocalNetwork(args.directory, base_port=args.base_port) as network:
                emit({"status": "running", "endpoints": network.endpoints, "stop": "Ctrl-C"})
                sys.stdout.flush()
                while all(process.is_alive() for process in network.processes.values()):
                    time.sleep(0.5)
                raise ValueError("a validator process exited; inspect state before resuming")
        elif args.command == "node":
            from .node import serve_node
            serve_node(str(args.directory), args.validator, args.port)
            return 0
        elif args.command == "dashboard":
            from .wallet import read_json
            dashboard(args.directory, args.port, read_json(args.checkpoint) if args.checkpoint else None)
            return 0
        elif args.command in ("transfer", "retire", "rotate", "resume"):
            from . import operations
            if args.command == "transfer":
                result = operations.transfer(args.directory, args.sender, args.recipient, args.amount)
            elif args.command == "retire":
                result = operations.retire(args.directory, args.family)
            elif args.command == "rotate":
                result = operations.rotate(args.directory, args.account)
            else:
                result = operations.resume(args.directory, args.pending)
            result = {key: value for key, value in result.items() if key != "block"}
        else:
            from .network import Coordinator
            from .wallet import read_json
            coordinator = Coordinator(args.directory)
            if args.command == "submit":
                result = coordinator.submit(read_json(args.transaction))
                result = {key: value for key, value in result.items() if key != "block"}
            else:
                ledger, _ = coordinator.snapshot()
                result = {"version": READER_VERSION, "chain_id": ledger.chain_id, "height": ledger.height, "tip": ledger.tip,
                          "retired_families": ledger.state["retired_families"],
                          "accounts": {name: {"balance": account["balance"], "nonce": account["nonce"],
                              "policy_version": account["policy"]["version"]} for name, account in ledger.state["accounts"].items()}}
                if "launch_profile" in ledger.genesis:
                    result["launch_profile"] = ledger.genesis["launch_profile"]
                    result["active_algorithms"] = list(ledger.active_algorithms)
        emit(result)
        if isinstance(result, dict) and (result.get("ok") is False or result.get("all_passed") is False or result.get("status") == "failed"):
            return 1
        return 0
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
        return 130
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f"CRYPTOGENESIS: {error}", file=sys.stderr)
        return 1
