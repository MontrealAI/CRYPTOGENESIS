"""Prove the immutable PQ-only policy on a disposable four-validator network."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cryptogenesis import governance, operations
from cryptogenesis.archive import verify_archive, write_archive
from cryptogenesis.ledger import (
    LedgerError, PQ_ONLY_ALGORITHMS, PQ_ONLY_LAUNCH_PROFILE, RESEARCH_RESERVE_ALGORITHM,
    block_message, envelope, make_policy, proof_message, tx_message,
)
from cryptogenesis.network import Coordinator, LocalNetwork, VALIDATORS, initialize
from cryptogenesis.node import NodeError
from cryptogenesis.wallet import load_wallet, new_keys, save_wallet, sign_message, write_json


def run(directory):
    pinned = initialize(directory, pq_only=True)
    public = directory / "public"
    checks = []

    def check(description, condition):
        checks.append({"description": description, "passed": bool(condition)})
        write_json(public / "progress.json", {"checks": checks}, replace=True)
        if not condition:
            raise RuntimeError(description)

    def refused(operation, reason):
        try:
            operation()
        except (LedgerError, NodeError) as error:
            return reason in str(error)
        return False

    algorithms = set(PQ_ONLY_ALGORITHMS)
    with LocalNetwork(directory) as network:
        coordinator = Coordinator(directory)
        chain, _ = coordinator.snapshot()
        backend = coordinator.crypto
        wallets = {}
        for actor in ("alice", "bob", *VALIDATORS):
            wallets[actor] = load_wallet(operations._wallet_path(directory, actor), backend)
        check("Four live validators and every genesis wallet have only the two standardized PQ suites",
              len(network.processes) == 4 and chain.genesis["launch_profile"] == PQ_ONLY_LAUNCH_PROFILE
              and chain.active_algorithms == PQ_ONLY_ALGORITHMS
              and chain.state["retired_families"] == ["elliptic-curve"]
              and all(set(wallet) == algorithms for wallet in wallets.values()))

        def current():
            return coordinator.snapshot()[0]

        def committed(transaction):
            return coordinator.submit(transaction)["delivery_complete"]

        body = chain.transaction("transfer", "alice", {"to": "bob", "amount": 17})
        signatures = sign_message(backend, wallets["alice"], tx_message(body))
        weak = {PQ_ONLY_ALGORITHMS[0]: signatures[PQ_ONLY_ALGORITHMS[0]]}
        check("A transfer signed by the lattice suite alone is refused",
              refused(lambda: coordinator.submit(envelope(body, weak)), "insufficient distinct"))
        check("A paired PQ transfer finalizes on all four validators",
              committed(envelope(body, signatures)))

        enrollment = new_keys(backend, PQ_ONLY_ALGORITHMS)
        chain = current()
        for extra in ("ed25519", RESEARCH_RESERVE_ALGORITHM):
            mixed = {**enrollment, **new_keys(backend, (extra,))}
            mixed.pop(PQ_ONLY_ALGORITHMS[1])
            register = chain.transaction("register", "carol", {"policy": make_policy(mixed.values())})
            signed = sign_message(backend, mixed, tx_message(register))
            check(f"Native signing does not make {extra} eligible for account enrollment",
                  refused(lambda: coordinator.submit(envelope(register, signed)), "not admitted"))
        register = chain.transaction("register", "carol", {"policy": make_policy(enrollment.values(), threshold=1)})
        check("Genesis security floor refuses even a paired enrollment declaring threshold one",
              refused(lambda: coordinator.submit(envelope(register, sign_message(backend, enrollment, tx_message(register)))),
                      "family threshold"))
        register = chain.transaction("register", "carol", {"policy": make_policy(enrollment.values())})
        check("Account enrollment accepts proofs from both approved PQ suites",
              committed(envelope(register, sign_message(backend, enrollment, tx_message(register)))))

        rotated = operations.rotate(directory, "alice")
        chain = current()
        old_policy = chain.state["accounts"]["alice"]["policy"]
        wallets["alice"] = load_wallet(operations._wallet_path(directory, "alice"), backend)
        check("An account migration preserves balance and replaces both PQ credentials",
              rotated["delivery_complete"] and old_policy["version"] == 2 and set(old_policy["keys"]) == algorithms
              and chain.state["accounts"]["alice"]["balance"] == 983)

        prepared = new_keys(backend, PQ_ONLY_ALGORITHMS)
        recover_to = new_keys(backend, PQ_ONLY_ALGORITHMS)
        prepare = chain.transaction("set_recovery", "alice", {"policy": make_policy(prepared.values(), version=2)})
        approvals = sign_message(backend, wallets["alice"], tx_message(prepare))
        proofs = sign_message(backend, prepared, proof_message(prepare))
        check("Prepared recovery requires possession of both keys",
              refused(lambda: coordinator.submit(envelope(prepare, approvals, {PQ_ONLY_ALGORITHMS[0]: proofs[PQ_ONLY_ALGORITHMS[0]]})),
                      "every new key") and committed(envelope(prepare, approvals, proofs)))
        chain = current()
        recover = chain.transaction("recover", "alice", {"policy": make_policy(recover_to.values(), version=3)})
        signatures = sign_message(backend, prepared, tx_message(recover))
        proof = sign_message(backend, recover_to, proof_message(recover))
        save_wallet(operations._wallet_path(directory, "alice", 3), recover_to)
        check("Both prepared PQ keys can recover the same account and consume the recovery policy",
              committed(envelope(recover, signatures, proof)) and "recovery" not in current().state["accounts"]["alice"])
        wallets["alice"] = recover_to

        target = VALIDATORS[-1]
        replacement = new_keys(backend, PQ_ONLY_ALGORITHMS)
        destination = operations._wallet_path(directory, target, 2)
        save_wallet(destination, replacement)
        chain = current()
        request = governance.prepare_request(chain, "rotate_validator", {
            "validator": target, "policy": make_policy(replacement.values(), version=2),
        })
        request_id = governance.inspect_request(chain, request)["request_id"]
        approved = [
            governance.sign_request(chain, request, request_id, operations._wallet_path(directory, validator),
                                    validator, algorithm)
            for validator in VALIDATORS[:3] for algorithm in PQ_ONLY_ALGORITHMS
        ]
        proof = [
            governance.sign_request(chain, request, request_id, destination, target, algorithm, purpose="proof")
            for algorithm in PQ_ONLY_ALGORITHMS
        ]
        check("Three identities with one missing governance signature cannot rotate a validator",
              refused(lambda: governance.combine_fragments(chain, request, request_id, approved[1:] + proof),
                      "insufficient distinct"))
        rotation = governance.combine_fragments(chain, request, request_id, approved + proof)
        check("Paired detached governance approvals and proofs rotate a validator",
              committed(rotation) and current().state["validators"][target]["version"] == 2)
        wallets[target] = replacement

        chain = current()
        denied = chain.transaction("admit_reserve", "governance", {"algorithm": RESEARCH_RESERVE_ALGORITHM})
        approved = {validator: sign_message(backend, wallets[validator], tx_message(denied))
                    for validator in VALIDATORS[:3]}
        check("Even a paired governance quorum cannot activate the classical reserve",
              refused(lambda: coordinator.submit(envelope(denied, approvals=approved)), "unavailable"))
        for family in ("lattice", "hash-based"):
            check(f"{family} cannot be retired below the immutable two-family floor",
                  refused(lambda: operations.retire(directory, family), "at least two signature families"))

        tx = chain.transaction("transfer", "alice", {"to": "bob", "amount": 5})
        signed_tx = envelope(tx, sign_message(backend, wallets["alice"], tx_message(tx)))
        proposal = chain.prepare_block([signed_tx])
        certificate = {}
        for validator in VALIDATORS[:3]:
            signatures = sign_message(backend, wallets[validator], block_message(proposal))
            certificate[validator] = {PQ_ONLY_ALGORITHMS[0]: signatures[PQ_ONLY_ALGORITHMS[0]]}
        check("Three slot-correct one-family finality votes cannot advance the head",
              refused(lambda: chain.fork().commit({"body": proposal, "certificate": certificate}),
                      "insufficient distinct"))

        offline_roles = VALIDATORS[-2:]
        for validator in offline_roles:
            network.stop_validator(validator)
        check("Loss of two validator roles halts new finality without changing the head",
              refused(lambda: coordinator.submit(signed_tx), "fewer than three")
              and current().height == chain.height and current().tip == chain.tip)
        for validator in offline_roles:
            network.start_validator(validator)
        retained = coordinator._pending_path(proposal)
        retry = coordinator.resume(retained)
        check("Restored quorum resumes the identical signed proposal",
              retry["delivery_complete"] and retry["block"]["body"] == proposal)
        head, blocks = coordinator.snapshot()

    bound_archive = public / "ledger.jsonl"
    write_archive(bound_archive, head.genesis, blocks)
    independently_replayed = verify_archive(bound_archive, expected_chain_id=pinned, expected_tip=head.tip)
    check("Independently replayed certificates always contain both PQ suites",
          independently_replayed.state == head.state and independently_replayed.height == head.height
          and all(set(signatures) == algorithms for block in blocks for signatures in block["certificate"].values()))
    balances = {actor: item["balance"] for actor, item in independently_replayed.state["accounts"].items()}
    check("Account identity and total allocation survive both migrations and recovery", balances == {
        "alice": 978, "bob": 22, "carol": 0,
    })
    report = {
        "schema": "cryptogenesis.pq-only-launch-evidence.v1", "result": "passed",
        "profile": PQ_ONLY_LAUNCH_PROFILE, "chain_id": pinned, "height": head.height, "tip": head.tip,
        "processes": len(VALIDATORS), "quorum": head.quorum, "two_families": list(PQ_ONLY_ALGORITHMS),
        "balances": balances, "archive_bytes": bound_archive.stat().st_size, "checks": checks,
        "scope": "valueless single-host qualification of an immutable lattice-and-hash signature floor",
        "production_qualified": False, "independent_third_family_qualified": False,
    }
    write_json(public / "report.json", report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.directory), indent=2))


if __name__ == "__main__":
    main()
