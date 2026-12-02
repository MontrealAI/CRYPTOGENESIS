"""Replay and rehearse governed migrations submitted to running valueless peers."""

from argparse import ArgumentParser
from contextlib import ExitStack
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from cryptogenesis.archive import verify_archive, write_archive
from cryptogenesis.ledger import LedgerError
from cryptogenesis.wallet import new_keys, read_json, write_json

from .distributed_peer import leader
from .faest_bridge import open_bridge as open_faest
from .live_admission import GOVERNED_ROUND_WAIT, submit
from .live_admission_campaign import LiveNetwork
from .native_monitor import observe
from .pq_restoration import SECOND_FAMILIES
from .prepared_pq import INCUMBENT_FAMILIES, SUITES
from .reserve_verifier import _ReplayCrypto, open_verifiers
from .restored_pq import REPLACEMENT
from .sqisign_bridge import open_bridge as open_sqisign
from .unified_campaign import BALANCES, ENTRANT, Campaign, balances, seal_path
from .unified_network import GOVERNED_SEAL_FORMAT, CachedCrypto, verify_certified
from .unified_rules import UnifiedLedger


SCHEMA = "cryptogenesis.governed-live-migration.v1"


def replay(directory, crypto, chain_id, tip, *, observe_certified=None):
    """Check every round seal against the signed native archive."""
    blocks = []

    def observe(_state, block):
        if block is not None:
            blocks.append(block)

    archive = verify_archive(directory / "ledger.jsonl", crypto=crypto, ledger_type=UnifiedLedger,
                             expected_chain_id=chain_id, expected_tip=tip, observe_state=observe)
    ledger = UnifiedLedger(read_json(directory / "genesis.json"), crypto=crypto)
    if ledger.chain_id != chain_id or len(list(directory.glob("seal-*.json"))) != len(blocks):
        raise LedgerError("governed live seals must cover the pinned archive")
    ledger.verify_genesis_possession(read_json(directory / "genesis-possession.json"))
    if observe_certified is not None:
        observe_certified(ledger, None)
    events = []
    for height, block in enumerate(blocks, 1):
        seal = read_json(seal_path(directory, height))
        if seal.get("format") != GOVERNED_SEAL_FORMAT or seal.get("native_block") != block:
            raise LedgerError("governed live round and archive bytes disagree")
        previous = set(ledger.state["retired_families"])
        ledger = verify_certified(ledger, seal)
        if observe_certified is not None:
            observe_certified(ledger, seal)
        intent, = block["body"]["transactions"]
        events.append({"height": height, "kind": intent["body"]["kind"], "round": seal["precommits"]["round"],
                       "new_retirements": sorted(set(ledger.state["retired_families"]) - previous),
                       "native_members": sorted(block["certificate"])})
    if ledger.tip != tip or ledger.state != archive.state:
        raise LedgerError("governed live and archive terminal states disagree")
    return {"schema": SCHEMA, "passed": True, "chain_id": chain_id, "tip": tip,
            "height": ledger.height, "balances": balances(ledger), "events": events}


class LiveMigration(Campaign):
    def certify(self, transaction, *, expected=None, scenario=None):
        if scenario is not None:
            raise LedgerError("governed live certification has no scenario-file interface")
        receiving = self.active if expected is None else expected
        receipt = submit(self.network.root / receiving[-1], transaction, governed=True)
        if not receipt["accepted"]:
            raise LedgerError(f"live governance admission refused: {receipt['reason']}")
        height = self.ledger.height + 1
        seal = self.network.collect(height, receiving)
        if seal["native_block"]["body"]["transactions"] != [transaction]:
            raise LedgerError("certified live body differs from the submitted intent")
        write_json(seal_path(self.output, height), seal)
        return seal

    def disable_suite(self, suite, active):
        for identity in tuple(self.network.members):
            self.network.stop(identity, graceful=True)
        self.network.outages = (*self.network.outages, suite)
        self.network.start(active)
        for identity in active:
            self.network.status(identity, self.ledger.height)

    def exit_family(self, family):
        body = self.ledger.transaction("retire_family", "governance", {"family": family})
        present = self.ordinary()
        disabled = next(suite for suite in present if self.ledger._family(suite) == family)
        survivor = tuple(suite for suite in present if suite != disabled)
        insufficient = self.governance(body, survivor)
        authorized = self.governance(body)
        spend = self.ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1})
        single_family_spend = self.owner_envelope(spend, route=(disabled,))
        height = self.ledger.height + 1
        withheld = leader(self.active, 0, height)
        available = tuple(identity for identity in self.active if identity != withheld)
        self.disable_suite(disabled, available)
        ingress = self.network.root / available[-1]
        self.check(f"{family}_one_family_governance_refused",
                   not submit(ingress, insufficient, governed=True)["accepted"])
        self.check(f"{family}_one_family_spend_refused",
                   not submit(ingress, single_family_spend, governed=True)["accepted"])
        seal = self.certify(authorized, expected=available)
        timeouts = [packet["signatures"] for group in seal["timeouts"] for packet in group]
        self.check(f"{family}_retired_with_missing_proposer_and_disabled_signer",
                   bool(timeouts) and seal["precommits"]["round"] >= 1
                   and all(disabled not in bundle for bundle in timeouts)
                   and all(disabled not in bundle for bundle in seal["native_block"]["certificate"].values())
                   and family in self.ledger.state["retired_families"])
        self.network.start((withheld,))
        restored = self.network.status(withheld, height)
        self.check(f"{family}_withheld_proposer_caught_up_from_authenticated_peer",
                   restored["tip"] == self.ledger.tip and restored["sources"][str(height)] == "peer-sync")

    def monitor(self, root, crypto, terminal):
        prefix = root / "monitor-prefix"
        prefix.mkdir(mode=0o700)
        for name in ("genesis.json", "genesis-possession.json"):
            copyfile(self.output / name, prefix / name)
        for height in range(1, terminal.height):
            copyfile(seal_path(self.output, height), seal_path(prefix, height))
        prior = self.network.seals[-1]["anchor"]["parent"]
        rejected = root / "untrusted-monitor"
        try:
            observe(prefix, rejected, crypto, terminal.chain_id, terminal.height - 1, terminal.chain_id,
                    self.active, self.network.fetch, 1)
        except LedgerError:
            self.check("monitor_refused_wrong_trusted_checkpoint", not rejected.exists())
        else:
            raise LedgerError("monitor accepted a wrong trusted checkpoint")
        report = observe(prefix, self.output / "monitor", crypto, terminal.chain_id, terminal.height - 1, prior,
                         self.active, self.network.fetch, 2)
        self.check("independent_monitor_exported_the_terminal_certificate_over_mtls",
                   report["tip"] == terminal.tip and report["height"] == terminal.height
                   and report["status"] == "no-valid-successor-observed"
                   and set(report["observations"][0]["certified"][terminal.tip]) == set(self.active))

    def exercise(self, monitor_crypto=None):
        self.genesis_evidence()
        entrant = new_keys(self.crypto, tuple(suite for suite in SUITES if self.genesis._family(suite) != self.first))
        started = monotonic()
        with TemporaryDirectory(prefix="cryptogenesis-live-migration-") as scratch:
            root = Path(scratch)
            with LiveNetwork(root, self.genesis, {**self.validators, ENTRANT: entrant}, tls=True,
                             governed=True) as network:
                self.network = network
                network.start(self.initial)
                self.certify(self.transfer(17))
                self.prepare_recovery(SUITES)
                self.exit_family(self.first)
                survivors = self.ordinary()
                self.move_owner("alice", new_keys(self.crypto, survivors), recovering=True)
                self.rotate_validator(self.initial[0], new_keys(self.crypto, survivors))
                self.certify(self.transfer(9))
                self.replace_seat(entrant)

                admission = self.ledger.transaction("admit_reserve", "governance", {"algorithm": REPLACEMENT})
                self.certify(self.governance(admission))
                self.check("admission_alone_does_not_make_restoration_ready", not self.ledger.restoration_ready())
                enrolled = (*survivors, REPLACEMENT)
                for owner, keys in self.owners.items():
                    self.move_owner(owner, {**{suite: keys[suite] for suite in survivors},
                                           **new_keys(self.crypto, (REPLACEMENT,))})
                self.prepare_recovery(enrolled)
                for identity in self.active:
                    keys = self.validators[identity]
                    self.rotate_validator(identity, {**{suite: keys[suite] for suite in survivors},
                                                     **new_keys(self.crypto, (REPLACEMENT,))})
                self.check("replacement_ready_after_owner_and_validator_enrollment", self.ledger.restoration_ready())
                self.exit_family(self.second)
                final_suites = self.ordinary()
                self.move_owner("alice", new_keys(self.crypto, final_suites), recovering=True)
                self.rotate_validator(ENTRANT, new_keys(self.crypto, final_suites))
                self.certify(self.transfer(11))
                terminal = self.ledger
                if monitor_crypto is not None:
                    self.monitor(root, monitor_crypto, terminal)

                offered = self.transfer(1)
                self.disable_suite(next(suite for suite in final_suites if suite != REPLACEMENT), self.active)
                receipt = submit(root / self.active[-1], offered, governed=True)
                sleep(GOVERNED_ROUND_WAIT + 2)
                self.check("another_signer_loss_left_the_certified_head_unchanged",
                           receipt["accepted"] and all(network.status(name, terminal.height)["tip"] == terminal.tip
                                                       for name in self.active)
                           and all(network.fetch(name, f"/certified/{terminal.height + 1}") is None
                                   for name in self.active))
                self.check("migration_uses_live_envelopes_and_preserves_ownership",
                           not (root / "plans").exists() and balances(terminal) == BALANCES)
                write_archive(self.output / "ledger.jsonl", terminal.genesis,
                              [seal["native_block"] for seal in network.seals],
                              crypto=self.crypto, ledger_type=UnifiedLedger)
        result = replay(self.output, self.crypto, terminal.chain_id, terminal.tip)
        report = {**result, "checks": self.checks, "scope": "valueless separate mTLS processes on one host",
                  "elapsed_milliseconds": round((monotonic() - started) * 1000)}
        write_json(self.output / "report.json", report)
        return report


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sqisign-archive", required=True, type=Path)
    parser.add_argument("--faest-archive", required=True, type=Path)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--validators", type=int, choices=(4, 7), default=4)
    parser.add_argument("--first", choices=sorted(INCUMBENT_FAMILIES), default="lattice")
    parser.add_argument("--second", choices=SECOND_FAMILIES, default="hash-based")
    parser.add_argument("--chain-id")
    parser.add_argument("--tip")
    parser.add_argument("--monitor", action="store_true", help="independently export the terminal block over mTLS")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args(argv)
    if args.verify and (not args.chain_id or not args.tip):
        parser.error("replay requires the trusted genesis and terminal commitments")
    if args.verify and args.monitor:
        parser.error("the monitor observes a running rehearsal")
    if args.output and args.first == args.second:
        parser.error("successive retirements require different families")
    try:
        with ExitStack() as stack:
            sqisign = stack.enter_context(open_sqisign(args.sqisign_archive, cmake_root=args.cmake_root))
            faest = stack.enter_context(open_faest(args.faest_archive))
            crypto = CachedCrypto(sqisign, faest)
            if args.verify:
                report = replay(args.verify, crypto, args.chain_id, args.tip)
            else:
                args.output.mkdir(mode=0o700)
                monitor_crypto = None
                if args.monitor:
                    backends = stack.enter_context(open_verifiers(args.sqisign_archive, args.faest_archive,
                                                                  cmake_root=args.cmake_root))
                    monitor_crypto = _ReplayCrypto(*backends)
                report = LiveMigration(args.output, crypto, args.first, args.second, args.validators).exercise(monitor_crypto)
    except (OSError, ValueError) as error:
        parser.exit(1, f"governed live migration: {error}\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
