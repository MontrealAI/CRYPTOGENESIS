"""Exercise genuine signatures through two staged research PQ-family retirements."""

import argparse
from itertools import combinations
import json
from pathlib import Path

from cryptogenesis.archive import write_archive
from cryptogenesis.ledger import LedgerError, block_id, block_message, envelope, make_policy, proof_message, tx_message
from cryptogenesis.wallet import new_keys, write_json

from .faest_bridge import open_bridge as open_faest
from .prepared_pq import INCUMBENT_FAMILIES, RESERVE
from .pq_regeneration import Rehearsal, circuit, declines, signatures
from .restored_pq import REPLACEMENT, RestoredCrypto, RestoredLedger
from .sqisign_bridge import open_bridge


SCHEMA = "cryptogenesis.pq-restoration-qualification.v1"
SECOND_FAMILIES = (*sorted(INCUMBENT_FAMILIES), "isogeny-research")


class RestorationRehearsal(Rehearsal):
    ledger_type = RestoredLedger

    def __init__(self, directory, crypto, first, second, validator_count):
        super().__init__(directory, crypto, first, validator_count)
        self.second = second

    def admit(self):
        body = self.chain.transaction("admit_reserve", "governance", {"algorithm": REPLACEMENT})
        proposed = envelope(body, approvals=self.authorization(tx_message(body), self.survivors))
        self.finalize([proposed])
        self.check("quorum_admitted_exact_replacement_without_restoring_margin_by_declaration",
                   self.chain.state["admitted_reserves"] == [REPLACEMENT] and not self.chain.restoration_ready())
        self.check("second_retirement_refused_before_authenticated_enrollment",
                   declines(lambda: self.chain.governance_retired_families(self.second), "needs authenticated enrollment"))

    def enroll_replacement(self):
        self.enrollment_suites = (*self.survivors, REPLACEMENT)
        for identity, keys in self.owners.items():
            staged = {suite: keys[suite] for suite in self.survivors}
            staged.update(new_keys(self.crypto, (REPLACEMENT,)))
            version = self.chain.state["accounts"][identity]["policy"]["version"]
            body = self.chain.transaction("rotate", identity, {"policy": make_policy(staged.values(), version + 1)})
            approvals = signatures(self.crypto, keys, tx_message(body), self.survivors)
            proofs = signatures(self.crypto, staged, proof_message(body), self.enrollment_suites)
            if identity == "alice":
                old_proofs = {suite: proofs[suite] for suite in self.survivors}
                self.check("owner_enrollment_requires_possession_of_the_new_defense",
                           declines(lambda: self.chain.prepare_block([envelope(body, approvals, old_proofs)]),
                                    "every new key"))
                reserve_alone = signatures(self.crypto, staged, tx_message(body), (REPLACEMENT,))
                self.check("replacement_possession_cannot_authorize_ownership_migration",
                           declines(lambda: self.chain.prepare_block([envelope(body, reserve_alone, proofs)]),
                                    "replacement remains dormant"))
            self.finalize([envelope(body, approvals, proofs)])
            self.owners[identity] = staged

        self.recovery = new_keys(self.crypto, self.enrollment_suites)
        version = self.chain.state["accounts"]["alice"]["policy"]["version"]
        body = self.chain.transaction("set_recovery", "alice", {"policy": make_policy(self.recovery.values(), version)})
        proofs = signatures(self.crypto, self.recovery, proof_message(body), self.enrollment_suites)
        self.finalize([envelope(body, self.sign_owner(body, self.survivors), proofs)])

        for identity, keys in self.validators.items():
            staged = {suite: keys[suite] for suite in self.survivors}
            staged.update(new_keys(self.crypto, (REPLACEMENT,)))
            version = self.chain.state["validators"][identity]["version"]
            body = self.chain.transaction("rotate_validator", "governance", {
                "validator": identity, "policy": make_policy(staged.values(), version + 1),
            })
            approvals = self.authorization(tx_message(body), self.survivors)
            proofs = signatures(self.crypto, staged, proof_message(body), self.enrollment_suites)
            self.finalize([envelope(body, proof=proofs, approvals=approvals)])
            self.validators[identity] = staged

        self.restored_height = self.chain.height
        self.check("third_family_restored_only_after_every_current_role_enrolled",
                   self.chain.restoration_ready() and set(self.chain.active_algorithms) == set(self.enrollment_suites))
        missing_recovery = self.chain.state
        del missing_recovery["accounts"]["alice"]["recovery"]["keys"][REPLACEMENT]
        self.check("readiness_includes_enrolled_recovery_policies", not self.chain.restoration_ready(missing_recovery))

    def exit_second_family(self):
        failed = tuple(suite for suite in self.survivors if self.chain._family(suite) == self.second)
        available = tuple(suite for suite in self.survivors if suite not in failed)
        if len(failed) != 1 or len(available) != 1:
            raise LedgerError("choose a different still-enrolled family for the second modeled loss")
        before = (self.chain.height, self.chain.tip)
        spend = self.transfer(11)
        failed_only = envelope(spend, self.sign_owner(spend, failed))
        self.check("second_compromised_family_alone_cannot_move_ownership",
                   declines(lambda: self.chain.prepare_block([failed_only]), "insufficient distinct"))
        reserved = envelope(spend, self.sign_owner(spend, (*available, REPLACEMENT)))
        self.check("enrolled_replacement_remains_dormant_for_ordinary_spending",
                   declines(lambda: self.chain.prepare_block([reserved]), "replacement remains dormant"))

        body = self.chain.transaction("retire_family", "governance", {"family": self.second})
        incomplete = envelope(body, approvals=self.authorization(tx_message(body), available))
        self.check("shared_outage_of_target_and_replacement_preserves_certified_head",
                   declines(lambda: self.chain.prepare_block([incomplete]), "insufficient distinct")
                   and (self.chain.height, self.chain.tip) == before)
        excluded = self.chain.governance_requirements(body)["excluded_families"]
        self.final_suites = self.chain.authorization_suites(excluded)
        approvals = self.authorization(tx_message(body), self.final_suites)
        proposal = self.chain.prepare_block([envelope(body, approvals=approvals)])
        certified = self.certificate(proposal, self.final_suites)
        partial = {**certified, "certificate": dict(list(certified["certificate"].items())[:-1])}
        self.check("second_exit_stalls_below_validator_quorum",
                   declines(lambda: self.chain.commit(partial), "distinct validator approvals")
                   and (self.chain.height, self.chain.tip) == before)
        self.record(certified)
        self.check("second_exit_is_certified_by_surviving_family_and_replacement",
                   set(self.final_suites) == {*available, REPLACEMENT} and self.chain.tip == block_id(proposal))

    def continue_after_second_loss(self):
        version = self.chain.state["accounts"]["alice"]["policy"]["version"]
        next_owner = new_keys(self.crypto, self.final_suites)
        body = self.chain.transaction("recover", "alice", {"policy": make_policy(next_owner.values(), version + 1)})
        possession = signatures(self.crypto, next_owner, proof_message(body), self.final_suites)
        recovery = self.sign_owner(body, self.final_suites, self.recovery)
        self.finalize([envelope(body, recovery, possession)])
        self.owners["alice"] = next_owner
        transfer = self.transfer(11)
        self.finalize([envelope(transfer, self.sign_owner(transfer, self.final_suites))])
        self.check("recovered_owner_spends_and_finality_resumes_after_second_modeled_loss",
                   self.chain.state["accounts"]["bob"]["balance"] == 37
                   and self.chain.state["accounts"]["alice"]["balance"] == 963)
        proposal = self.chain.prepare_block([])
        anchor = self.chain.tip
        self.check("third_loss_requires_halt_without_a_further_replacement",
                   declines(lambda: self.chain.commit(self.certificate(proposal, (REPLACEMENT,))),
                            "insufficient distinct") and self.chain.tip == anchor)

    def run(self):
        self.prepare()
        body = self.chain.transaction("admit_reserve", "governance", {"algorithm": REPLACEMENT})
        suites = self.chain.authorization_suites(self.chain.state["retired_families"])
        signed = envelope(body, approvals=self.authorization(tx_message(body), suites))
        self.check("replacement_admission_is_refused_before_first_incumbent_exit",
                   declines(lambda: self.chain.prepare_block([signed]), "requires one retired"))
        self.exit_incumbent()
        self.migrate()
        self.admit()
        self.enroll_replacement()
        self.exit_second_family()
        self.continue_after_second_loss()

        archive, possession = self.directory / "ledger.jsonl", self.directory / "genesis-possession.json"
        write_archive(archive, self.chain.genesis, self.blocks, crypto=self.crypto, ledger_type=RestoredLedger)
        replayed = circuit(archive, possession, RestoredCrypto(self.crypto.bridge, self.crypto.replacement),
                           self.chain.chain_id, self.chain.tip, ledger_type=RestoredLedger)
        self.check("pinned_public_history_replays_both_retirements_and_full_ownership",
                   self.chain.state == replayed.state and self.chain.height == replayed.height
                   and {self.family, self.second} <= set(replayed.state["retired_families"]))
        result = {
            "schema": SCHEMA, "scope": "isolated valueless state-machine rehearsal",
            "chain_id": replayed.chain_id, "tip": replayed.tip, "height": replayed.height,
            "validators": replayed.validator_count, "quorum": replayed.quorum,
            "first_retired_family": self.family, "second_retired_family": self.second,
            "restored_margin_height": self.restored_height,
            "restored_suites": list(self.enrollment_suites), "surviving_suites": list(self.final_suites),
            "balances": {name: account["balance"] for name, account in replayed.state["accounts"].items()},
            "checks": self.checks, "passed": all(self.checks.values()),
            "providers": {"sqisign": self.crypto.bridge.identity, "faest": self.crypto.replacement.identity,
                          "openssl": self.crypto.standard.version},
            "ordinary_authorizing_pairs_after_restoration": {
                "prepared_replacement": 1,
                "conventional_always_on_two_of_three": len(tuple(combinations(self.enrollment_suites, 2))),
            },
            "production_assurance": False,
        }
        write_json(self.directory / "report.json", result)
        return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqisign-archive", required=True, type=Path)
    parser.add_argument("--faest-archive", required=True, type=Path)
    parser.add_argument("--cmake-root", type=Path)
    parser.add_argument("--first", choices=sorted(INCUMBENT_FAMILIES), default="lattice")
    parser.add_argument("--second", choices=SECOND_FAMILIES)
    parser.add_argument("--validators", type=int, choices=(4, 7), default=4)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--verify", type=Path)
    parser.add_argument("--chain-id")
    parser.add_argument("--tip")
    args = parser.parse_args(argv)
    second = args.second or next(iter(INCUMBENT_FAMILIES - {args.first}))
    if args.verify and (not args.chain_id or not args.tip):
        parser.error("public replay requires independent --chain-id and --tip commitments")
    if args.output and args.first == second:
        parser.error("the modeled failures must select two distinct PQ families")
    try:
        with open_bridge(args.sqisign_archive, cmake_root=args.cmake_root) as sqisign, open_faest(args.faest_archive) as faest:
            crypto = RestoredCrypto(sqisign, faest)
            if args.verify:
                replayed = circuit(args.verify / "ledger.jsonl", args.verify / "genesis-possession.json", crypto,
                                   args.chain_id, args.tip, ledger_type=RestoredLedger)
                result = {"chain_id": replayed.chain_id, "tip": replayed.tip, "height": replayed.height,
                          "balances": {name: item["balance"] for name, item in replayed.state["accounts"].items()}}
            else:
                args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
                result = RestorationRehearsal(args.output, crypto, args.first, second, args.validators).run()
    except (OSError, ValueError) as error:
        parser.exit(1, f"PQ restoration qualification: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
