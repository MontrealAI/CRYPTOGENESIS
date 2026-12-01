"""Certify a valueless, staged PQ-family exit with real, isolated signatures."""

import argparse
from itertools import combinations
import json
from pathlib import Path

from cryptogenesis.archive import verify_archive, write_archive
from cryptogenesis.ledger import (
    Ledger, LedgerError, PQ_ONLY_ALGORITHMS, RESEARCH_RESERVE_ALGORITHM, block_id,
    block_message, envelope, make_genesis, make_policy, proof_message, tx_message,
)
from cryptogenesis.wallet import new_keys, read_json, write_json

from .prepared_pq import (
    INCUMBENT_FAMILIES, PreparedCrypto, PreparedLedger, RESERVE, SUITES, genesis, genesis_possession,
)
from .sqisign_bridge import open_bridge


SCHEMA = "cryptogenesis.prepared-pq-qualification.v1"
CLASSICAL = ("ed25519", RESEARCH_RESERVE_ALGORITHM)


def signatures(crypto, keys, message, algorithms):
    return {algorithm: crypto.sign(keys[algorithm], message) for algorithm in algorithms}


def declines(operation, reason):
    try:
        operation()
    except LedgerError as error:
        if reason in str(error):
            return True
        raise
    return False


def circuit(archive, possession, crypto, chain_id, tip, *, ledger_type=PreparedLedger):
    replayed = verify_archive(archive, crypto=crypto, ledger_type=ledger_type,
                             expected_chain_id=chain_id, expected_tip=tip)
    replayed.verify_genesis_possession(read_json(possession))
    return replayed


class Rehearsal:
    ledger_type = PreparedLedger

    def __init__(self, directory, crypto, family, validator_count):
        self.directory = directory
        self.crypto = crypto
        self.family = family
        self.validators = {f"v{number}": new_keys(crypto, SUITES) for number in range(1, validator_count + 1)}
        self.owners = {owner: new_keys(crypto, SUITES) for owner in ("alice", "bob")}
        initial = genesis(
            {name: {"balance": balance, "policy": make_policy(self.owners[name].values())}
             for name, balance in (("alice", 1000), ("bob", 0))},
            {name: make_policy(keys.values()) for name, keys in self.validators.items()},
            f"CRYPTOGENESIS disposable PQ qualification {family}", profile=self.ledger_type._PROFILE,
        )
        self.chain = self.ledger_type(initial, crypto)
        self.blocks = []
        self.checks = {}

    def check(self, name, passed):
        self.checks[name] = bool(passed)
        write_json(self.directory / "progress.json", self.checks, replace=True)
        if not passed:
            raise LedgerError(f"prepared PQ qualification failed: {name}")

    def enroll(self):
        chain_id = self.chain.chain_id
        proof = {"chain_id": chain_id}
        for role, wallets in (("accounts", self.owners), ("validators", self.validators)):
            proof[role] = {
                identity: signatures(self.crypto, keys, genesis_possession(chain_id, role, identity), SUITES)
                for identity, keys in wallets.items()
            }
        self.chain.verify_genesis_possession(proof)
        write_json(self.directory / "genesis-possession.json", proof)
        self.check("every_owner_and_validator_proved_possession_of_all_three_suites",
                   all(len(bundle) == 3 for role in ("accounts", "validators") for bundle in proof[role].values()))
        self.check("ordinary_ledger_declines_experimental_genesis",
                   declines(lambda: Ledger(self.chain.genesis), "invalid PQ-only valueless genesis profile"))

    def authorization(self, message, algorithms, count=None):
        members = list(self.validators)[:self.chain.quorum if count is None else count]
        return {member: signatures(self.crypto, self.validators[member], message, algorithms) for member in members}

    def certificate(self, proposal, algorithms, count=None):
        return {"body": proposal, "certificate": self.authorization(block_message(proposal), algorithms, count)}

    def record(self, certified):
        result = self.chain.commit(certified)
        self.blocks.append(certified)
        return result

    def finalize(self, transactions):
        proposal = self.chain.prepare_block(transactions)
        suite = self.chain.authorization_suites(self.chain.finality_retired_families(proposal))
        return self.record(self.certificate(proposal, suite))

    def transfer(self, amount):
        return self.chain.transaction("transfer", "alice", {"to": "bob", "amount": amount})

    def sign_owner(self, body, algorithms, keys=None):
        return signatures(self.crypto, self.owners["alice"] if keys is None else keys,
                          tx_message(body), algorithms)

    def prepare(self):
        self.enroll()
        def incumbent_policy(keys):
            return make_policy(keys[suite] for suite in PQ_ONLY_ALGORITHMS)

        incumbent = Ledger(make_genesis(
            {name: {"balance": self.chain.state["accounts"][name]["balance"], "policy": incumbent_policy(keys)}
             for name, keys in self.owners.items()},
            {name: incumbent_policy(keys) for name, keys in self.validators.items()}, pq_only=True,
        ))
        self.check("matched_standardized_incumbent_has_no_family_exit_path",
                   declines(lambda: incumbent.governance_retired_families(self.family), "at least two signature families"))

        first = self.transfer(17)
        classical_keys = new_keys(self.crypto, CLASSICAL)
        classical = signatures(self.crypto, classical_keys, tx_message(first), CLASSICAL)
        self.check("signed_classical_family_pair_declined",
                   declines(lambda: self.chain.prepare_block([envelope(first, classical)]), "not registered"))
        alternate = self.sign_owner(first, (PQ_ONLY_ALGORITHMS[0], RESERVE))
        self.check("ordinary_healthy_spend_cannot_use_the_dormant_reserve",
                   declines(lambda: self.chain.prepare_block([envelope(first, alternate)]), "reserve is dormant"))
        self.finalize([envelope(first, self.sign_owner(first, PQ_ONLY_ALGORITHMS))])

        self.recovery = new_keys(self.crypto, SUITES)
        prepare = self.chain.transaction("set_recovery", "alice", {"policy": make_policy(self.recovery.values())})
        possession = signatures(self.crypto, self.recovery, proof_message(prepare), SUITES)
        self.finalize([envelope(prepare, self.sign_owner(prepare, PQ_ONLY_ALGORITHMS), possession)])
        self.check("healthy_transfer_and_independent_wallet_enrollment_certified_before_incident",
                   self.chain.height == 2 and "recovery" in self.chain.state["accounts"]["alice"])

    def exit_incumbent(self):
        failed = tuple(suite for suite in PQ_ONLY_ALGORITHMS if self.chain._family(suite) == self.family)
        remaining = tuple(suite for suite in PQ_ONLY_ALGORITHMS if suite not in failed)
        retirement = self.chain.transaction("retire_family", "governance", {"family": self.family})
        before = (self.chain.height, self.chain.tip)
        transfer = self.transfer(9)
        compromised = envelope(transfer, self.sign_owner(transfer, failed))
        unavailable = envelope(transfer, self.sign_owner(transfer, remaining))
        self.check("valid_signature_from_single_modeled_compromised_family_cannot_spend",
                   declines(lambda: self.chain.prepare_block([compromised]), "insufficient distinct"))
        self.check("unavailability_of_one_incumbent_separately_prevents_ordinary_spending",
                   declines(lambda: self.chain.prepare_block([unavailable]), "insufficient distinct"))
        compromised_approval = self.authorization(tx_message(retirement), failed)
        self.check("same_modeled_compromise_cannot_approve_a_retirement",
                   declines(lambda: self.chain.prepare_block([envelope(retirement, approvals=compromised_approval)]),
                            "only surviving signature families"))
        shared_outage = self.authorization(tx_message(retirement), remaining)
        self.check("loss_of_incumbent_and_reserve_signing_stops_clean_retirement",
                   declines(lambda: self.chain.prepare_block([envelope(retirement, approvals=shared_outage)]),
                            "insufficient distinct") and (self.chain.height, self.chain.tip) == before)

        exclusions = self.chain.governance_requirements(retirement)["excluded_families"]
        self.survivors = self.chain.authorization_suites(exclusions)
        authorized = envelope(retirement, approvals=self.authorization(tx_message(retirement), self.survivors))
        proposal = self.chain.prepare_block([authorized])
        self.check("retirement_is_a_separate_atomic_block",
                   declines(lambda: self.chain.prepare_block([authorized, unavailable]), "own block"))
        certified = self.certificate(proposal, self.survivors)
        partial = {"body": proposal, "certificate": dict(list(certified["certificate"].items())[:-1])}
        self.check("interrupted_finality_preserves_the_parent",
                   declines(lambda: self.chain.commit(partial), "distinct validator approvals")
                   and (self.chain.height, self.chain.tip) == before)
        self.record(certified)
        self.check("same_proposal_certifies_after_quorum_restoration",
                   self.chain.tip == block_id(proposal) and self.family in self.chain.state["retired_families"]
                   and set(self.survivors) == {*remaining, RESERVE})

    def migrate(self):
        old = self.chain.state["accounts"]["alice"]["policy"]["version"]
        new_owner = new_keys(self.crypto, self.survivors)
        recovery = self.chain.transaction("recover", "alice", {"policy": make_policy(new_owner.values(), version=old + 1)})
        fresh_proofs = signatures(self.crypto, new_owner, proof_message(recovery), self.survivors)
        prior_signatures = self.sign_owner(recovery, self.survivors, self.recovery)
        self.finalize([envelope(recovery, prior_signatures, fresh_proofs)])
        self.owners["alice"] = new_owner

        member = next(iter(self.validators))
        old_validator = self.chain.state["validators"][member]["version"]
        new_validator = new_keys(self.crypto, self.survivors)
        rotate = self.chain.transaction("rotate_validator", "governance", {
            "validator": member, "policy": make_policy(new_validator.values(), version=old_validator + 1),
        })
        approvals = self.authorization(tx_message(rotate), self.survivors)
        proofs = signatures(self.crypto, new_validator, proof_message(rotate), self.survivors)
        self.finalize([envelope(rotate, proof=proofs, approvals=approvals)])
        self.validators[member] = new_validator
        state = self.chain.state
        self.check("owner_recovery_is_consumed_and_migrated_validator_has_proven_new_keys",
                   state["accounts"]["alice"]["policy"]["version"] == old + 1
                   and "recovery" not in state["accounts"]["alice"]
                   and state["validators"][member]["version"] == old_validator + 1)
        transfer = self.transfer(9)
        self.finalize([envelope(transfer, self.sign_owner(transfer, self.survivors))])
        self.check("legitimate_spend_certifies_under_migrated_owner_and_validator",
                   self.chain.state["accounts"]["bob"]["balance"] == 26)

    def subsequent_loss(self):
        before = (self.chain.height, self.chain.tip)
        proposal = self.chain.prepare_block([])
        survivor = next(suite for suite in self.survivors if suite != RESERVE)
        self.check("second_loss_leaves_no_clean_certificate_without_changing_ownership",
                   declines(lambda: self.chain.commit(self.certificate(proposal, (RESERVE,))), "insufficient distinct")
                   and (self.chain.height, self.chain.tip) == before)
        self.check("valid_signatures_from_the_second_modeled_compromised_family_alone_cannot_certify",
                   declines(lambda: self.chain.commit(self.certificate(proposal, (survivor,))), "insufficient distinct")
                   and (self.chain.height, self.chain.tip) == before)
        self.check("retiring_a_second_family_is_below_the_fixed_safety_floor",
                   declines(lambda: self.chain.governance_retired_families(self.chain._family(survivor)),
                            "at least two signature families"))
        admission = self.chain.transaction("admit_reserve", "governance", {"algorithm": RESEARCH_RESERVE_ALGORITHM})
        approvals = self.authorization(tx_message(admission), self.survivors)
        self.check("restoration_cannot_be_claimed_via_the_classical_research_reserve",
                   declines(lambda: self.chain.prepare_block([envelope(admission, approvals=approvals)]),
                            "reserve admission is unavailable"))

    def run(self):
        self.prepare()
        self.exit_incumbent()
        self.migrate()
        self.subsequent_loss()
        archive = self.directory / "ledger.jsonl"
        possession = self.directory / "genesis-possession.json"
        write_archive(archive, self.chain.genesis, self.blocks, crypto=self.crypto, ledger_type=PreparedLedger)
        replayed = circuit(archive, possession, PreparedCrypto(self.crypto.bridge), self.chain.chain_id, self.chain.tip)
        self.check("public_replay_matches_certified_ownership_and_active_families",
                   replayed.height == self.chain.height and replayed.state == self.chain.state)
        state = replayed.state
        result = {
            "schema": SCHEMA, "source": self.crypto.bridge.identity, "openssl": self.crypto.standard.version,
            "scope": "isolated valueless certified-history rehearsal",
            "chain_id": replayed.chain_id, "tip": replayed.tip, "height": replayed.height,
            "validator_identities": len(self.validators), "quorum": replayed.quorum,
            "checks": self.checks, "passed": all(self.checks.values()),
            "retired_pq_family": self.family, "clean_surviving_suites": list(self.survivors),
            "balances": {owner: account["balance"] for owner, account in state["accounts"].items()},
            "comparison": {
                "incumbent_dual_pq": {"healthy_authorizing_pairs": 1, "can_retire_an_incumbent_family": False},
                "conventional_always_on_threshold": {"healthy_authorizing_pairs": len(tuple(combinations(SUITES, 2)))},
                "prepared_reserve": {"healthy_authorizing_pairs": 1, "conditional_clean_authority_after_retirement": True},
            },
            "soundness_conditions": [
                "The research SQIsign suite and surviving standardized suite both remain sound.",
                "Enough separately enrolled roles retain signing availability and accept a single head.",
                "Hash, randomness, hardware, verifier and custody dependencies can be correlated.",
                "Joint compromise of the reserve and an incumbent is outside the authority safety bound.",
            ],
            "additional_qualified_defense_admitted": False, "defensive_margin_restored": False,
        }
        write_json(self.directory / "report.json", result)
        return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqisign-archive", type=Path, required=True)
    parser.add_argument("--cmake-root", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="write a fresh disposable history")
    mode.add_argument("--verify", type=Path, help="replay a public disposable history")
    parser.add_argument("--chain-id")
    parser.add_argument("--tip")
    parser.add_argument("--validators", type=int, choices=(4, 7), default=4)
    parser.add_argument("--retire", choices=sorted(INCUMBENT_FAMILIES), default="lattice")
    args = parser.parse_args(argv)
    if args.verify and (not args.chain_id or not args.tip):
        parser.error("public replay requires a trusted --chain-id and --tip")
    try:
        with open_bridge(args.sqisign_archive, cmake_root=args.cmake_root) as bridge:
            crypto = PreparedCrypto(bridge)
            if args.verify:
                replayed = circuit(args.verify / "ledger.jsonl", args.verify / "genesis-possession.json",
                                   crypto, args.chain_id, args.tip)
                result = {"chain_id": replayed.chain_id, "tip": replayed.tip, "height": replayed.height,
                          "balances": {name: item["balance"] for name, item in replayed.state["accounts"].items()}}
            else:
                args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
                result = Rehearsal(args.output, crypto, args.retire, args.validators).run()
    except (OSError, ValueError) as error:
        parser.exit(1, f"prepared PQ qualification: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
