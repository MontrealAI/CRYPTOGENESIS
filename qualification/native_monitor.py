"""Observe and export signed valueless native history through pinned mTLS peers."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path

from cryptogenesis.archive import write_archive
from cryptogenesis.ledger import LedgerError
from cryptogenesis.peer_tls import Credentials, PeerClient, certificate_pin, read_topology
from cryptogenesis.wallet import read_json, write_json

from .reserve_verifier import _ReplayCrypto, open_verifiers
from .unified_campaign import seal_path
from .unified_network import verify_certified
from .unified_rules import UnifiedLedger


def survey(ledger, names, fetch, pool):
    """Check all served successors against one certified parent."""
    height = ledger.height + 1
    path = f"/certified/{height}"
    verified = {}
    rejected, silent = [], []
    for name, seal in zip(names, pool.map(lambda name: fetch(name, path), names), strict=True):
        if seal is None:
            silent.append(name)
            continue
        try:
            advanced = verify_certified(ledger, seal)
        except (ValueError, TypeError, KeyError):
            rejected.append(name)
            continue
        verified.setdefault(advanced.tip, (advanced, seal, []))[2].append(name)
    return verified, {"height": height, "certified": {tip: r[2] for tip, r in sorted(verified.items())},
                      "rejected": rejected, "no_certificate_observed": silent}


def observe(source, output, crypto, chain_id, checkpoint_height, checkpoint_tip, names, fetch, limit):
    """Verify the retained floor and compare public successor proofs from all queried peers."""
    genesis = read_json(source / "genesis.json")
    possession = read_json(source / "genesis-possession.json")
    ledger = UnifiedLedger(genesis, crypto=crypto)
    if ledger.chain_id != chain_id:
        raise LedgerError("monitoring history differs from the independently trusted genesis")
    ledger.verify_genesis_possession(possession)
    if not 1 <= limit <= 32 or checkpoint_height < 0 or not 1 <= len(names) <= 32:
        raise LedgerError("monitoring requires a bounded peer set and successor limit")
    length = len(list(source.glob("seal-*.json")))
    if checkpoint_height > length or (checkpoint_height == 0 and checkpoint_tip != ledger.tip):
        raise LedgerError("retained history does not reach its trusted checkpoint")
    seals = []
    for height in range(1, length + 1):
        seal = read_json(seal_path(source, height))
        ledger = verify_certified(ledger, seal)
        if height == checkpoint_height and ledger.tip != checkpoint_tip:
            raise LedgerError("retained history differs at its trusted checkpoint")
        seals.append(seal)

    events = []
    conflicts = {}
    status = "successor-budget-complete"
    with ThreadPoolExecutor(max_workers=min(7, len(names)), thread_name_prefix="native-monitor") as pool:
        for _ in range(limit):
            height = ledger.height + 1
            verified, event = survey(ledger, names, fetch, pool)
            events.append(event)
            if not verified:
                status = "no-valid-successor-observed"
                break
            if len(verified) != 1:
                status = "conflicting-certificates-observed"
                conflicts = {tip: r[1] for tip, r in verified.items()}
                break
            ledger, seal, _ = next(iter(verified.values()))
            seals.append(seal)

    output.mkdir(mode=0o700)
    write_json(output / "genesis.json", genesis)
    write_json(output / "genesis-possession.json", possession)
    for height, seal in enumerate(seals, 1):
        write_json(seal_path(output, height), seal)
    write_archive(output / "ledger.jsonl", genesis, [seal["native_block"] for seal in seals],
                  crypto=crypto, ledger_type=UnifiedLedger)
    if conflicts:
        write_json(output / "conflicts.json", conflicts)
    report = {"format": "cryptogenesis.valueless-native-monitor.v1", "chain_id": chain_id,
              "checkpoint_height": checkpoint_height, "checkpoint_tip": checkpoint_tip, "height": ledger.height,
              "tip": ledger.tip, "status": status, "observations": events,
              "scope": "verified publicly certified history and bounded observations of configured peers"}
    write_json(output / "report.json", report)
    return report


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    for name in ("source", "output", "topology", "ca", "certificate", "tls-key",
                 "sqisign-archive", "faest-archive"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--cmake-root", type=Path)
    for name in ("topology-sha256", "chain-id", "checkpoint-tip"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--checkpoint-height", required=True, type=int)
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args(argv)
    try:
        topology = read_topology(args.topology, args.topology_sha256, args.chain_id)
        if certificate_pin(args.certificate) not in topology.observer_pins:
            raise LedgerError("native monitoring requires a separately enrolled observer credential")
        client = PeerClient(Credentials(args.ca, args.certificate, args.tls_key))

        def fetch(name, path):
            return client.fetch(topology.endpoints[name], path)

        with ExitStack() as stack:
            backends = stack.enter_context(open_verifiers(args.sqisign_archive, args.faest_archive,
                                                          cmake_root=args.cmake_root))
            report = observe(args.source, args.output, _ReplayCrypto(*backends), args.chain_id, args.checkpoint_height,
                             args.checkpoint_tip, tuple(sorted(topology.endpoints)), fetch, args.limit)
    except (OSError, ValueError) as error:
        parser.exit(1, f"native monitoring stopped: {error}\n")
    return 2 if report["status"] == "conflicting-certificates-observed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
