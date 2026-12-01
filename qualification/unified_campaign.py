"""Qualify two PQ-family exits on a single valueless distributed history."""

from argparse import ArgumentParser
from contextlib import ExitStack
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis.archive import verify_archive, write_archive
from cryptogenesis.codec import digest
from cryptogenesis.ledger import (
    Ledger, LedgerError, block_id, envelope, make_genesis, make_policy, proof_message, tx_message,
)
from cryptogenesis.wallet import new_keys, read_json, write_json

from .faest_bridge import _open_bridges as open_faest_builds
from .prepared_pq import ASSET, INCUMBENT_FAMILIES, SUITES, genesis_possession
from .pq_regeneration import declines, signatures
from .pq_restoration import SECOND_FAMILIES
from .restored_pq import REPLACEMENT, RestoredCrypto
from .sqisign_bridge import open_bridge as open_sqisign
from .sqisign_continuum import _rust_bridge
from .unified_network import Network, verify_certified
from .distributed_peer import get_peer_value
from .peer_tls_fixture import transport_checks
from .unified_rules import PROFILE, UnifiedLedger


SCHEMA = "cryptogenesis.unified-pq-qualification.v1"
BALANCES = {"alice": 963, "bob": 37}
ENTRANT = "reserve-member"


def balances(ledger):
    return {name: account["balance"] for name, account in ledger.state["accounts"].items()}


def seal_path(directory, height):
    return directory / f"seal-{height:03d}.json"


class Campaign:
    """Supply signed disposable intents. Live peer processes produce every certificate."""

    def __init__(self, output, crypto, first, second, size, *, use_tls=False):
        self.output, self.crypto, self.first, self.second = output, crypto, first, second
        self.initial = tuple(f"v{number}" for number in range(1, size + 1))
        self.validators = {identity: new_keys(crypto, SUITES) for identity in self.initial}
        self.owners = {name: new_keys(crypto, SUITES) for name in BALANCES}
        initial = make_genesis(
            {name: {"balance": balance, "policy": make_policy(self.owners[name].values())}
             for name, balance in (("alice", 1000), ("bob", 0))},
            {name: make_policy(keys.values()) for name, keys in self.validators.items()},
            f"CRYPTOGENESIS disposable unified PQ qualification {first}/{second}",
            pq_only=True, native_asset=dict(ASSET), validator_replacement=True,
        )
        initial["launch_profile"] = PROFILE
        self.genesis = UnifiedLedger(initial, crypto=crypto)
        self.outages = ()
        self.checks = {}
        self.faults = {}
        self.use_tls = use_tls

    @property
    def ledger(self):
        return self.network.ledger

    @property
    def active(self):
        return tuple(sorted(self.ledger.state["validators"]))

    def check(self, name, condition):
        self.checks[name] = bool(condition)
        write_json(self.output / "progress.json", self.checks, replace=True)
        if not condition:
            raise LedgerError(f"unified campaign failed: {name}")

    def genesis_evidence(self):
        chain_id = self.genesis.chain_id
        possession = {"chain_id": chain_id}
        for role, wallets in (("accounts", self.owners), ("validators", self.validators)):
            possession[role] = {
                identity: signatures(self.crypto, keys, genesis_possession(chain_id, role, identity), SUITES)
                for identity, keys in wallets.items()
            }
        self.genesis.verify_genesis_possession(possession)
        write_json(self.output / "genesis.json", self.genesis.genesis)
        write_json(self.output / "genesis-possession.json", possession)
        self.check("standard_ledger_rejects_the_valueless_research_profile",
                   declines(lambda: Ledger(self.genesis.genesis, crypto=self.crypto.standard), "invalid PQ-only"))

    def ordinary(self):
        return self.ledger.authorization_suites(self.ledger.state["retired_families"])

    def owner_envelope(self, body, *, signing=None, possession=None, route=None):
        owner = body["actor"]
        keys = self.owners[owner] if signing is None else signing
        route = self.ordinary() if route is None else route
        proof = signatures(self.crypto, possession, proof_message(body), possession) if possession else None
        return envelope(body, signatures(self.crypto, keys, tx_message(body), route), proof=proof)

    def governance(self, body, route=None, *, possession=None):
        if route is None:
            retirement = self.ledger.governance_requirements(body)["excluded_families"]
            route = self.ledger.authorization_suites(retirement)
        approvals = {identity: signatures(self.crypto, self.validators[identity], tx_message(body), route)
                     for identity in self.active[:self.ledger.quorum]}
        proof = signatures(self.crypto, possession, proof_message(body), possession) if possession else None
        return envelope(body, approvals=approvals, proof=proof)

    def transfer(self, amount):
        body = self.ledger.transaction("transfer", "alice", {"to": "bob", "amount": amount})
        return self.owner_envelope(body)

    def finish(self, height, expected):
        seal = self.network.finalize(height, expected=expected)
        write_json(seal_path(self.output, height), seal)
        return seal

    def certify(self, transaction, *, alternatives=(), expected=None, scenario=None):
        receiving = self.active if expected is None else expected
        height = self.network.publish([transaction], alternatives=alternatives,
                                      outages=self.outages, scenario=scenario)
        return self.finish(height, receiving)

    def prepare_recovery(self, suites):
        self.recovery = new_keys(self.crypto, suites)
        version = self.ledger.state["accounts"]["alice"]["policy"]["version"]
        body = self.ledger.transaction("set_recovery", "alice", {"policy": make_policy(self.recovery.values(), version)})
        self.certify(self.owner_envelope(body, possession=self.recovery))

    def move_owner(self, owner, keys, *, recovering=False):
        prior = self.ledger.state["accounts"][owner]
        version = prior["policy"]["version"] + 1
        body = self.ledger.transaction("recover" if recovering else "rotate", owner,
                                       {"policy": make_policy(keys.values(), version)})
        transaction = self.owner_envelope(body, signing=self.recovery if recovering else None, possession=keys)
        if REPLACEMENT in keys and REPLACEMENT not in self.ordinary():
            sole_reserve = self.owner_envelope(body, signing=keys, possession=keys, route=(REPLACEMENT,))
            self.check(f"{owner}_dormant_replacement_cannot_authorize_enrollment",
                       declines(lambda: self.ledger.prepare_block([sole_reserve]), "replacement remains dormant"))
        self.certify(transaction)
        self.owners[owner] = keys
        current = self.ledger.state["accounts"][owner]
        self.check(f"{owner}_policy_{version}_keeps_ownership_and_balance",
                   current["policy"]["version"] == version and current["balance"] == prior["balance"]
                   and (not recovering or "recovery" not in current))

    def rotate_validator(self, identity, keys, *, interrupt=False):
        version = self.ledger.state["validators"][identity]["version"] + 1
        body = self.ledger.transaction("rotate_validator", "governance", {
            "validator": identity, "policy": make_policy(keys.values(), version),
        })
        self.network.stage_wallet(identity, version, keys)
        scenario = {"interrupt": identity} if interrupt else None
        expected = tuple(member for member in self.active if not interrupt or member != identity)
        seal = self.certify(self.governance(body, possession=keys), scenario=scenario, expected=expected)
        self.validators[identity] = keys
        self.check(f"{identity}_installed_policy_{version}_with_possession",
                   self.ledger.state["validators"][identity]["version"] == version)
        if interrupt:
            height = seal["native_block"]["body"]["height"]
            interrupted = self.network.wait_interruption(identity, height)
            old_pid = self.network.stop(identity)
            self.network.start((identity,))
            resumed = self.network.status(identity, height)
            self.faults["interrupted_install"] = {
                "fixture": interrupted, "prior_pid": old_pid, "resumed": resumed,
            }
            self.check("interrupted_install_restarted_at_the_exact_certified_head",
                       interrupted["tip"] == self.ledger.tip and interrupted["prior_store_height"] == height - 1
                       and interrupted["pid"] == old_pid and resumed["tip"] == self.ledger.tip
                       and resumed["pid"] != old_pid and resumed["initial_height"] == height
                       and resumed["store_height"] == height)

    def replace_seat(self, keys):
        outgoing = self.active[-1]
        old_roster = self.active
        body = self.ledger.transaction("replace_validator", "governance", {
            "outgoing": outgoing, "incoming": ENTRANT, "policy": make_policy(keys.values()),
        })
        self.certify(self.governance(body, possession=keys), expected=old_roster)
        self.check("certified_roster_replaces_exactly_one_seat",
                   set(self.active) == (set(old_roster) - {outgoing}) | {ENTRANT}
                   and self.ledger.state["retired_validators"] == [outgoing])
        self.validators.pop(outgoing)
        self.validators[ENTRANT] = keys
        self.network.start((ENTRANT,))
        entrant = self.network.status(ENTRANT, self.ledger.height)
        self.check("entrant_installed_the_certified_prefix_before_participating",
                   entrant["tip"] == self.ledger.tip and entrant["height"] == self.ledger.height
                   and entrant["store_height"] == self.ledger.height and entrant["active"]
                   and len(entrant["sources"]) == self.ledger.height
                   and set(entrant["sources"].values()) == {"peer-sync"})
        self.network.stop(outgoing)
        self.faults["entrant_catchup"] = entrant

    def retire(self, family, *, partition=False):
        ordinary = self.ordinary()
        unavailable = next(suite for suite in ordinary if self.ledger._family(suite) == family)
        body = self.ledger.transaction("retire_family", "governance", {"family": family})
        remaining = tuple(suite for suite in ordinary if suite != unavailable)
        spend = self.ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1})
        failed_signatures = self.owner_envelope(spend, route=(unavailable,))
        survivor_only = self.governance(body, remaining)
        self.check(f"{family}_one_family_cannot_spend_or_certify_retirement",
                   declines(lambda: self.ledger.prepare_block([failed_signatures]), "insufficient distinct")
                   and declines(lambda: self.ledger.prepare_block([survivor_only]), "insufficient distinct"))
        transaction = self.governance(body)
        desired = block_id(self.ledger.prepare_block([transaction]))
        old_alternative = self.transfer(1)
        self.outages = (*self.outages, unavailable)
        if partition:
            boundary = self.ledger.quorum - 1
            parts = (self.active[:boundary], self.active[boundary:])
            anchor = self.ledger.tip
            height = self.network.publish([transaction], alternatives=([old_alternative],),
                                          outages=self.outages, scenario={"partition": [list(group) for group in parts]})
            observed = self.network.observe_halt(height, self.active)
            self.faults["partition"] = {
                "groups": [list(group) for group in parts],
                "disabled_signing_suites": list(self.outages),
                "observation": observed,
            }
            self.check("partition_below_quorum_left_the_parent_unchanged",
                       max(map(len, parts)) < self.ledger.quorum and observed["tip"] == anchor)
            self.network.heal(height)
            seal = self.finish(height, self.active)
        else:
            seal = self.certify(transaction, alternatives=([old_alternative],))
        self.check(f"{family}_signed_retirement_won_without_the_outaged_suite",
                   self.ledger.tip == desired and family in self.ledger.state["retired_families"]
                   and all(unavailable not in signed for signed in seal["precommits"]["signatures"].values()))

    def recovery_operations(self, entrant):
        healthy = self.initial[1:]
        self.network.start(healthy)
        if self.use_tls:
            checks = transport_checks(self.network.transport, healthy[0], get_peer_value)
            for name, passed in checks.items():
                self.check(name, passed)
            self.faults["transport"] = {"profile": "TLS 1.3 and pinned mutual leaf authentication", "checks": checks}
        first = self.certify(self.transfer(17), expected=healthy)
        self.check("first_proposer_loss_required_authenticated_round_progression", first["precommits"]["round"] >= 1)
        withheld = self.initial[0]
        self.network.start((withheld,))
        caught_up = self.network.status(withheld, 1)
        self.faults["withheld_proposer_catchup"] = caught_up
        self.check("withheld_proposer_caught_up_directly_from_peers",
                   caught_up["tip"] == self.ledger.tip and caught_up["store_height"] == 1
                   and caught_up["sources"] == {"1": "peer-sync"})
        self.prepare_recovery(SUITES)
        self.retire(self.first)
        survivors = self.ordinary()
        self.move_owner("alice", new_keys(self.crypto, survivors), recovering=True)
        self.rotate_validator(withheld, new_keys(self.crypto, survivors), interrupt=True)
        seal = self.certify(self.transfer(8), alternatives=([self.transfer(9)],), scenario="split-lock")
        self.check("competing_spends_recovered_from_authenticated_split_locks",
                   len(seal["lock_observations"]) >= 2 and seal["precommits"]["round"] >= 2
                   and balances(self.ledger) == {"alice": 974, "bob": 26})
        self.replace_seat(entrant)

        admit = self.ledger.transaction("admit_reserve", "governance", {"algorithm": REPLACEMENT})
        self.certify(self.governance(admit))
        self.check("admission_alone_cannot_enable_a_second_retirement",
                   not self.ledger.restoration_ready() and declines(
                       lambda: self.ledger.governance_retired_families(self.second), "needs authenticated enrollment"))
        enrolled = (*survivors, REPLACEMENT)
        for owner, keys in self.owners.items():
            next_keys = {suite: keys[suite] for suite in survivors}
            next_keys.update(new_keys(self.crypto, (REPLACEMENT,)))
            self.move_owner(owner, next_keys)
        self.prepare_recovery(enrolled)
        for identity in self.active:
            next_keys = {suite: self.validators[identity][suite] for suite in survivors}
            next_keys.update(new_keys(self.crypto, (REPLACEMENT,)))
            self.rotate_validator(identity, next_keys)
        self.check("every_current_policy_enrolled_the_dormant_replacement",
                   self.ledger.restoration_ready() and set(self.ledger.active_algorithms) == set(enrolled))
        restored_height = self.ledger.height

        self.retire(self.second, partition=True)
        final_suites = self.ordinary()
        self.move_owner("alice", new_keys(self.crypto, final_suites), recovering=True)
        self.rotate_validator(ENTRANT, new_keys(self.crypto, final_suites))
        self.certify(self.transfer(11))
        self.check("finalized_transfers_preserved_the_original_allocation", balances(self.ledger) == BALANCES)

        further = next(suite for suite in final_suites if suite != REPLACEMENT)
        anchor = self.ledger.tip
        disabled = (*self.outages, further)
        height = self.network.publish([], outages=disabled)
        observed = self.network.observe_halt(height, self.active)
        self.faults["third_loss"] = {"disabled_signing_suites": list(disabled), "observation": observed}
        self.check("further_loss_kept_the_certified_head_and_ownership",
                   observed["tip"] == anchor and balances(self.ledger) == BALANCES)
        return restored_height

    def run(self):
        started = perf_counter_ns()
        self.genesis_evidence()
        entrant = new_keys(self.crypto, tuple(suite for suite in SUITES if self.genesis._family(suite) != self.first))
        with TemporaryDirectory(prefix="cryptogenesis-unified-peers-") as scratch:
            with Network(Path(scratch), self.genesis, {**self.validators, ENTRANT: entrant},
                         use_tls=self.use_tls) as network:
                self.network = network
                restored_height = self.recovery_operations(entrant)
                ledger = self.ledger
                write_archive(self.output / "ledger.jsonl", self.genesis.genesis,
                              [seal["native_block"] for seal in network.seals], crypto=self.crypto,
                              ledger_type=UnifiedLedger)
        write_json(self.output / "live-observations.json", self.faults)
        replayed = verify_campaign(self.output, self.crypto, ledger.chain_id, ledger.tip)
        self.check("pinned_public_replay_restored_the_same_ownership_and_terminal_state",
                   replayed["height"] == ledger.height and replayed["balances"] == BALANCES)
        report = {
            **replayed, "checks": self.checks, "fault_observations": self.faults,
            "restored_margin_height": restored_height,
            "elapsed_milliseconds": (perf_counter_ns() - started) // 1_000_000,
            "scope": "real disposable signatures and direct loopback peers on one host",
        }
        write_json(self.output / "report.json", report)
        return report


def verify_campaign(directory, crypto, chain_pin, tip_pin):
    """Replay the native archive, independently authenticated round seals and genesis possession."""
    archived = []

    def retain_block(_, block):
        if block is not None:
            archived.append(block)

    final = verify_archive(directory / "ledger.jsonl", crypto=crypto, ledger_type=UnifiedLedger,
                           expected_chain_id=chain_pin, expected_tip=tip_pin, observe_state=retain_block)
    ledger = UnifiedLedger(read_json(directory / "genesis.json"), crypto=crypto)
    if ledger.chain_id != chain_pin:
        raise LedgerError("unified seals do not begin at the trusted genesis pin")
    ledger.verify_genesis_possession(read_json(directory / "genesis-possession.json"))
    if len(archived) != ledger.validator_count + 15 or len(list(directory.glob("seal-*.json"))) != len(archived):
        raise LedgerError("unified evidence must cover the complete campaign")
    expected_operations = [
        "transfer", "set_recovery", "retire_family", "recover", "rotate_validator", "transfer",
        "replace_validator", "admit_reserve", "rotate", "rotate", "set_recovery",
        *(["rotate_validator"] * ledger.validator_count),
        "retire_family", "recover", "rotate_validator", "transfer",
    ]
    events = []
    for height, (block, expected_kind) in enumerate(zip(archived, expected_operations, strict=True), 1):
        seal = read_json(seal_path(directory, height))
        advanced = verify_certified(ledger, seal)
        if seal["native_block"] != block:
            raise LedgerError("native and round-certified block bytes disagree")
        new_families = set(advanced.state["retired_families"]) - set(ledger.state["retired_families"])
        operations = [operation["body"]["kind"] for operation in block["body"]["transactions"]]
        if operations != [expected_kind]:
            raise LedgerError("the signed operation sequence differs from the unified campaign")
        route = ledger.authorization_suites(ledger.finality_retired_families(block["body"]))
        for certificate in (seal["prevotes"]["signatures"], seal["precommits"]["signatures"], block["certificate"]):
            if not all(set(bundle) == set(route) for bundle in certificate.values()):
                raise LedgerError("phase certificate used a suite outside the certified route")
        candidates = [[item["body"] for item in body["transactions"]] for body in seal["candidates"]]
        if new_families and sorted([item["kind"] for item in body] for body in candidates) != [
            ["retire_family"], ["transfer"],
        ]:
            raise LedgerError("a family transition needs a verified same-parent ordinary alternative")
        if height == 6 and (
            len(candidates) != 2 or any(len(body) != 1 or body[0]["kind"] != "transfer" for body in candidates)
            or {body[0]["payload"]["amount"] for body in candidates} != {8, 9}
        ):
            raise LedgerError("the competing locks must bind both certified spending alternatives")
        events.append({
            "height": height, "epoch_before": ledger.state["epoch"], "epoch_after": advanced.state["epoch"],
            "round": seal["precommits"]["round"], "retired": sorted(new_families), "route": list(route),
            "native_signers": sorted(block["certificate"]), "operations": operations,
            "candidate_count": len(seal["candidates"]), "lock_count": len(seal["lock_observations"]),
        })
        ledger = advanced
    retired = [(index, event["retired"][0]) for index, event in enumerate(events) if event["retired"]]
    if (len(retired) != 2 or retired[0][0] != 2 or retired[1][0] != len(events) - 4
            or events[0]["round"] < 1 or min(events[5]["round"], events[5]["lock_count"]) < 2
            or ledger.state != final.state or ledger.tip != tip_pin or balances(ledger) != BALANCES):
        raise LedgerError("public replay differs from the qualified unified campaign")
    return {
        "schema": SCHEMA, "passed": True, "chain_id": ledger.chain_id, "tip": ledger.tip, "height": ledger.height,
        "validators": ledger.validator_count, "quorum": ledger.quorum, "balances": balances(ledger),
        "retirements": [{"height": index + 1, "family": family} for index, family in retired],
        "receipt": digest("unified-pq-campaign-v1", {"chain_id": ledger.chain_id, "tip": ledger.tip, "events": events}),
        "events": events,
        "providers": {"sqisign": crypto.bridge.identity, "faest": crypto.replacement.identity,
                      "openssl": crypto.standard.version},
    }


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sqisign-archive", type=Path, required=True)
    parser.add_argument("--faest-archive", type=Path, required=True)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--sqisign-rust-source", type=Path)
    parser.add_argument("--rust-root", type=Path)
    parser.add_argument("--cargo-cache", type=Path)
    parser.add_argument("--faest-optimized", action="store_true")
    parser.add_argument("--mtls", action="store_true", help="qualify pinned mutual TLS on the disposable peers")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="run and retain a new public campaign")
    mode.add_argument("--verify", type=Path, help="replay a campaign using public files")
    parser.add_argument("--chain-id")
    parser.add_argument("--tip")
    parser.add_argument("--validators", type=int, choices=(4, 7), default=4)
    parser.add_argument("--first", choices=sorted(INCUMBENT_FAMILIES), default="lattice")
    parser.add_argument("--second", choices=SECOND_FAMILIES)
    args = parser.parse_args(argv)
    second = args.second or next(iter(INCUMBENT_FAMILIES - {args.first}))
    alternative_build = (args.sqisign_rust_source, args.rust_root, args.cargo_cache)
    if args.verify and (not args.chain_id or not args.tip):
        parser.error("public replay requires trusted --chain-id and --tip")
    if args.verify and args.mtls:
        parser.error("transport checks apply to live runs")
    if args.output and args.first == second:
        parser.error("the campaign requires two distinct families")
    if any(alternative_build) and not all(alternative_build):
        parser.error("Rust replay requires --sqisign-rust-source, --rust-root and --cargo-cache")
    if args.output and (any(alternative_build) or args.faest_optimized):
        parser.error("alternative providers are available for public replay")
    try:
        with ExitStack() as stack:
            sqisign = stack.enter_context(_rust_bridge(*alternative_build) if all(alternative_build)
                                          else open_sqisign(args.sqisign_archive, cmake_root=args.cmake_root))
            build = "optimized" if args.faest_optimized else "reference"
            faest = stack.enter_context(open_faest_builds(args.faest_archive, (build,)))[build]
            crypto = RestoredCrypto(sqisign, faest)
            if args.verify:
                result = verify_campaign(args.verify, crypto, args.chain_id, args.tip)
            else:
                args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
                result = Campaign(args.output, crypto, args.first, second, args.validators, use_tls=args.mtls).run()
    except (OSError, ValueError) as error:
        parser.exit(1, f"unified qualification: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
