"""Continue an exact, already signed proposal after a relay fails."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import time

from .codec import canonical
from .history import HistoryError
from .history_renewal import retained_checkpoint
from .network import Coordinator
from .node import NodeError


def _observe(coordinator, ledger, context, peer):
    validator, endpoint = peer
    try:
        response = coordinator._request(endpoint, "/pending-vote",
                                        token=coordinator.control["tokens"][validator], data=context)
        if type(response) is not dict or set(response) != {"record"}:
            raise NodeError("invalid pending vote response")
        record = response["record"]
        if record is not None:
            if (type(record) is not dict or set(record) != {"format", "proposal", "vote"}
                    or record["format"] != "cryptogenesis.vote-lock.v1"
                    or type(record["vote"]) is not dict or record["vote"].get("validator") != validator):
                raise NodeError("pending vote is not from the expected validator")
            ledger.validate_vote(record["proposal"], record["vote"])
        return True, record
    except (ValueError, KeyError, TypeError):
        return False, None


def _preflight(history_state, checkpoint):
    if history_state is not None:
        if retained_checkpoint(history_state) != checkpoint:
            raise HistoryError("retained checkpoint advanced; repeat the history check")


def continue_once(coordinator: Coordinator, *, history_state=None):
    """Observe finalized history and preserve existing locks across relay failure."""
    try:
        checkpoint = retained_checkpoint(history_state) if history_state is not None else None
    except HistoryError as exc:
        return {"status": "checkpoint_unavailable", "detail": str(exc)}
    try:
        ledger, blocks = coordinator.snapshot(checkpoint=checkpoint)
    except NodeError as exc:
        return {"status": "no_verified_history", "detail": str(exc)}
    try:
        _preflight(history_state, checkpoint)
    except HistoryError as exc:
        return {"status": "checkpoint_unavailable", "detail": str(exc)}
    synced = coordinator.synchronize(ledger, blocks)
    context = {"chain_id": ledger.chain_id, "height": ledger.height + 1, "parent_hash": ledger.tip}
    report = {"height": ledger.height, "parent_hash": ledger.tip, "quorum": ledger.quorum,
              "synchronized_peers": sorted(synced)}
    if checkpoint is not None:
        report["checkpoint"] = checkpoint
    endpoints = coordinator.endpoints()
    candidates = {}
    available = []
    read_peers = [(peer, endpoints[peer]) for peer in synced]
    with ThreadPoolExecutor(max_workers=ledger.validator_count) as pool:
        readings = pool.map(lambda peer: _observe(coordinator, ledger, context, peer), read_peers)
        for (peer, _), (accepted, record) in zip(read_peers, readings):
            if not accepted:
                continue
            available.append(peer)
            if record is not None:
                proposal = record["proposal"]
                identifier = record["vote"]["block_id"]
                group = candidates.setdefault(identifier, {"body": proposal, "certificate": {}})
                if canonical(group["body"]) != canonical(proposal):
                    raise NodeError("different pending proposals have the same block identifier")
                group["certificate"][peer] = record["vote"]["signatures"]

    report.update(available_peers=sorted(available), observed_locks={
        identifier: sorted(group["certificate"]) for identifier, group in sorted(candidates.items())
    })
    if len(available) < ledger.quorum:
        return {**report, "status": "waiting_for_quorum"}
    if not candidates:
        return {**report, "status": "idle"}
    finalized = [group for group in candidates.values() if len(group["certificate"]) >= ledger.quorum]
    if len(finalized) > 1:
        raise NodeError("multiple conflicting certificates; stop and retain the observations")
    try:
        _preflight(history_state, checkpoint)
        if finalized:
            receipt = coordinator._deliver(finalized[0], ledger, blocks)
        elif len(candidates) > 1:
            return {**report, "status": "held_conflicting_locks"}
        else:
            (candidate,) = candidates.values()
            faults = (ledger.validator_count - 1) // 3
            support = ledger.quorum - faults
            if len(candidate["certificate"]) < support:
                return {**report, "status": "waiting_for_signed_support", "required_support": support}
            receipt = coordinator._coordinate(candidate["body"], ledger, blocks)
    except HistoryError as exc:
        return {**report, "status": "checkpoint_unavailable", "detail": str(exc)}
    except NodeError:
        return {**report, "status": "waiting_for_delivery", "detail": "repeat against the next verified snapshot"}
    if not receipt["committed_nodes"]:
        return {**report, "status": "waiting_for_delivery", "candidate": receipt["block_id"]}
    return {
        **report,
        "status": "continued",
        "height": receipt["height"],
        "block_id": receipt["block_id"],
        "certificate_validators": receipt["certificate_validators"],
        "committed_nodes": receipt["committed_nodes"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--follow", action="store_true", help="follow pending exact proposals until interrupted")
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--history-state", type=Path,
                        help="require a fresh independently bootstrapped checkpoint from this protected directory")
    args = parser.parse_args(argv)
    if not 0.25 <= args.interval <= 60:
        parser.error("--interval must be between 0.25 and 60 seconds")
    try:
        coordinator = Coordinator(args.directory)
        previous = None
        while True:
            result = continue_once(coordinator, history_state=args.history_state)
            if result != previous:
                print(json.dumps(result, sort_keys=True), flush=True)
                previous = result
            if not args.follow:
                return 0 if result["status"] in {"continued", "idle"} else 2
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError) as exc:
        print(f"Continuation stopped: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
