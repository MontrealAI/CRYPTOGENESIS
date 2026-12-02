"""Replay durable timeout recovery with disposable signatures and no network transport."""

import argparse
from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from cryptogenesis.codec import digest, loads
from cryptogenesis.ledger import LedgerError

from .distributed_peer import Peer, signed_message
from .live_admission import LiveRoutes
from .prepared_pq import RESERVE
from .restored_pq import RestoredCrypto
from .sqisign_bridge import open_bridge
from .unified_campaign import Campaign
from .unified_rules import UnifiedLedger


@contextmanager
def _peer(path, campaign):
    with closing(sqlite3.connect(path, isolation_level=None)) as database:
        local = campaign.initial[-1]
        crypto = RestoredCrypto(campaign.crypto.bridge, campaign.crypto.replacement)
        ledger = UnifiedLedger(campaign.genesis.genesis, crypto=crypto)
        yield Peer(local, None, database, LiveRoutes(ledger, governed=True), [],
                   campaign.validators[local], SimpleNamespace(), None)


def _exercise(directory, crypto, count):
    campaign = Campaign(directory, crypto, "lattice", "hash-based", count)
    quorum = campaign.genesis.quorum
    ordinary = LiveRoutes(campaign.genesis, governed=True)
    fallback = LiveRoutes(campaign.genesis, governed=True, outages=("ml-dsa-65",))
    packets = []
    for index, validator in enumerate(campaign.initial[:quorum]):
        rules = fallback if index == quorum - 1 else ordinary
        packet = {"kind": "timeout", "validator": validator, "round": 0}
        packet["signatures"] = rules.sign_packet(campaign.validators[validator], packet, signed_message(rules, packet))
        if not packet["signatures"]:
            raise LedgerError("the disposable wallet cannot sign its prepared timeout")
        packets.append(packet)
    routes = [sorted(packet["signatures"]) for packet in packets]
    if len({tuple(pair) for pair in routes}) != 2 or RESERVE not in routes[-1]:
        raise LedgerError("the signed timeout rehearsal must use both prepared routes")

    durable = directory / "durable.sqlite3"
    with _peer(durable, campaign) as first:
        for packet in packets:
            first.receive(packet)
        first.consensus()
        if first.number != 1:
            raise LedgerError("authentic mixed timeout quorum did not advance the peer")

    legacy = directory / "legacy.sqlite3"
    with _peer(legacy, campaign) as before:
        before.db.execute("INSERT INTO peer_state VALUES ('round', 1)")
    with _peer(legacy, campaign) as control:
        if control.number != 1 or control.quorum("timeout", 0):
            raise LedgerError("a round-only legacy record unexpectedly retained packet evidence")
        legacy_initial_count = len(control.quorum("timeout", 0))

    with _peer(durable, campaign) as restarted:
        relayed = loads(restarted.server.wire)
        if restarted.number != 1 or restarted.own or restarted.quorum("timeout", 0) != packets or relayed != packets:
            raise LedgerError("reopened peer did not independently verify and relay its authentic proof")
    with _peer(legacy, campaign) as recovered:
        for packet in relayed:
            recovered.receive(packet)
        if recovered.quorum("timeout", 0) != packets:
            raise LedgerError("legacy peer could not reacquire authentic timeout evidence")
    with _peer(legacy, campaign) as verified:
        if verified.quorum("timeout", 0) != packets:
            raise LedgerError("a recovered legacy proof did not survive a later restart")
    return {
        "validators": count, "quorum": quorum, "parent": ordinary.anchor,
        "route_by_packet": routes, "proof_commitment": digest("governed-timeout-restart-evidence", packets),
        "restarted_round": restarted.number, "verified_relay_packets": len(relayed),
        "legacy_before_relay_packets": legacy_initial_count, "legacy_after_second_restart_packets": quorum,
        "wire_bytes": len(restarted.server.wire),
    }


def qualify(archive, *, cmake_root=None):
    with open_bridge(archive, cmake_root=cmake_root) as reserve, TemporaryDirectory(prefix="timeout-retention-") as folder:
        crypto = RestoredCrypto(reserve, None)
        results = []
        for count in (4, 7):
            directory = Path(folder) / str(count)
            directory.mkdir()
            results.append(_exercise(directory, crypto, count))
        return {"schema": "cryptogenesis.governed-timeout-retention.v1", "cases": results,
                "scope": "offline journal and relay with real disposable ML-DSA, SLH-DSA, and SQIsign signatures",
                "providers": {"sqisign": reserve.identity, "incumbents": crypto.standard.version}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqisign-archive", required=True, type=Path)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.output.exists() or args.output.is_symlink():
            raise ValueError("choose a new signed timeout evidence file")
        result = qualify(args.sqisign_archive, cmake_root=args.cmake_root)
        with args.output.open("x", encoding="utf-8") as destination:
            json.dump(result, destination, indent=2, sort_keys=True)
            destination.write("\n")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"governed timeout qualification: {exc}\n")


if __name__ == "__main__":
    main()
