"""Replay a one-seat PQ validator handover under both supported quorum sizes."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import tempfile

from . import archive, governance
from .crypto import OpenSSLCrypto
from .ledger import Ledger, LedgerError, PQ_ONLY_ALGORITHMS, block_message, envelope, make_genesis, make_policy, tx_message
from .node import Store
from .wallet import new_keys, save_wallet, sign_message, write_json


def _rejected(operation):
    try:
        operation()
    except ValueError:
        return True
    return False


def run_case(output, size):
    output = Path(output)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="membership-installation-") as directory:
        work = Path(directory)
        backend = OpenSSLCrypto()
        members = [f"validator-{index}" for index in range(1, size + 1)]
        outgoing, incoming = members[0], "incoming"
        keys = {name: new_keys(backend, PQ_ONLY_ALGORITHMS) for name in (*members, incoming, "alice", "bob")}
        policies = {name: make_policy(keyset.values()) for name, keyset in keys.items()}
        genesis = make_genesis(
            {name: {"balance": count, "policy": policies[name]} for name, count in (("alice", 100), ("bob", 0))},
            {name: policies[name] for name in members}, name=f"Valueless {size}-validator handover",
            pq_only=True, validator_replacement=True)
        chain = Ledger(genesis, crypto=backend)
        checks, blocks = {}, []
        def check(label, passed):
            checks[label] = bool(passed)
            if not checks[label]:
                raise LedgerError(f"membership qualification failed: {label}")
        def block(body, roles):
            return {"body": body, "certificate": {name: sign_message(backend, keys[name], block_message(body))
                                                  for name in roles}}
        def transfer(amount):
            intent = chain.transaction("transfer", "alice", {"to": "bob", "amount": amount})
            return envelope(intent, sign_message(backend, keys["alice"], tx_message(intent)))
        old_quorum = members[:chain.quorum]
        new_quorum = [incoming, *members[1:chain.quorum]]
        initial = block(chain.prepare_block([transfer(7)]), old_quorum)
        chain.commit(initial)
        blocks.append(initial)
        request = governance.prepare_request(chain, "replace_validator",
                                             {"outgoing": outgoing, "incoming": incoming, "policy": policies[incoming]})
        request_id = governance.inspect_request(chain, request)["request_id"]
        fragments = []
        for name in [*old_quorum, incoming]:
            path = work / f"{name}.wallet.json"
            save_wallet(path, keys[name])
            usage = "proof" if name == incoming else "approve"
            for algorithm in PQ_ONLY_ALGORITHMS:
                fragments.append(governance.sign_request(chain, request, request_id, path, name, algorithm, purpose=usage))
        check("entrant cannot approve its own admission",
              _rejected(lambda: governance.sign_request(chain, request, request_id, work / "incoming.wallet.json",
                                                        incoming, PQ_ONLY_ALGORITHMS[0])))
        check("all entrant keys require possession proofs",
              _rejected(lambda: governance.combine_fragments(chain, request, request_id, fragments[:-1])))
        check("governance needs an incumbent quorum",
              _rejected(lambda: governance.combine_fragments(chain, request, request_id, fragments[2:])))
        tx = governance.combine_fragments(chain, request, request_id, fragments)
        check("replacement is an isolated certified transition",
              _rejected(lambda: chain.prepare_block([tx, transfer(1)])))
        body = chain.prepare_block([tx])
        check("prospective quorum cannot certify its own transition",
              _rejected(lambda: chain.fork().commit(block(body, new_quorum))))
        old_head = chain.tip
        old_accounts = chain.state["accounts"]
        handover = block(body, old_quorum)
        chain.commit(handover)
        blocks.append(handover)
        check("handover keeps balances, identities, supply, and set size",
              old_accounts == chain.state["accounts"] and chain.validator_count == size and body["parent_hash"] == old_head)
        check("membership change advances the governance epoch",
              chain.state["epoch"] == 1 and chain.state["governance_nonce"] == 1)
        expected = {incoming, *members[1:]}
        check("only the intended role changes and the outgoing role is tombstoned",
              set(chain.state["validators"]) == expected and chain.state["retired_validators"] == [outgoing])
        check("admission request is stale after finalization", _rejected(lambda: governance.inspect_request(chain, request)))
        for identity, policy, label in ((outgoing, policies[incoming], "former validator identity cannot return"),
                                        ("fresh-role", policies[outgoing], "departed validator keys cannot be re-enrolled")):
            check(label, _rejected(lambda: governance.prepare_request(chain, "replace_validator",
                  {"outgoing": incoming, "incoming": identity, "policy": policy})))
        post = chain.prepare_block([transfer(10)])
        check("departed validator cannot contribute to a new certificate",
              _rejected(lambda: chain.fork().commit(block(post, old_quorum))))
        third = block(post, new_quorum)
        chain.commit(third)
        blocks.append(third)
        balances = {name: account["balance"] for name, account in chain.state["accounts"].items()}
        check("entrant and surviving incumbents certify the next transfer", balances == {"alice": 83, "bob": 17})
        with closing(Store(work / "observer", genesis)) as observer:
            for certified in blocks:
                observer.commit(certified)
        with closing(Store(work / "observer", genesis)) as recovered:
            check("persistent observer reconstructs the new set after restart",
                  recovered.status()["tip"] == chain.tip and recovered.ledger.state == chain.state)
        path = output / "ledger.jsonl"
        archive.write_archive(path, genesis, blocks)
        independent = archive.verify_archive(path, expected_chain_id=chain.chain_id, expected_tip=chain.tip)
        check("full replay reproduces every certified state", independent.height == 3 and independent.state == chain.state)
        report = {"scope": "PQ-only new-genesis state-machine, detached signers and durable observer on one host",
                  "validators": size, "quorum": chain.quorum, "height": chain.height,
                  "chain_id": chain.chain_id, "tip": chain.tip, "balances": balances,
                  "handover_signers": old_quorum, "next_block_signers": new_quorum, "checks": checks}
        write_json(output / "report.json", report)
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    args.directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    results = [run_case(args.directory / str(size), size) for size in (4, 7)]
    write_json(args.directory / "public-summary.json", results)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
