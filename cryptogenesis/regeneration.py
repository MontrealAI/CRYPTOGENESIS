"""Run real reserve admission and sequential retirement on disposable local chains."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import secrets
import time

from . import operations
from .archive import verify_archive, write_archive
from .crypto import DEFAULT_ALGORITHMS, RESERVE_ALGORITHMS, SUPPORTED_ALGORITHMS, OpenSSLCrypto
from .ledger import Ledger, LedgerError, envelope, make_genesis, make_policy, tx_message
from .network import Coordinator, LocalNetwork, VALIDATORS
from .wallet import load_wallet, new_keys, read_json, save_wallet, write_json

RESERVE = "rsa-pss-3072-sha384"
SEQUENCES = (("elliptic-curve", "lattice"), ("elliptic-curve", "hash-based"))


def initialize(directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    crypto = OpenSSLCrypto()
    wallets = {name: new_keys(crypto) for name in ("alice", "bob", *VALIDATORS)}
    genesis = make_genesis(
        {
            "alice": {"balance": 1000, "policy": make_policy(wallets["alice"].values())},
            "bob": {"balance": 0, "policy": make_policy(wallets["bob"].values())},
        },
        {name: make_policy(wallets[name].values()) for name in VALIDATORS},
        "CRYPTOGENESIS REGENESIS disposable valueless experiment",
        survivor_only_retirement=True,
        research_reserve=True,
    )
    for name, keys in wallets.items():
        save_wallet(directory / "wallets" / f"{name}.wallet.json", keys)
    write_json(directory / "genesis.json", genesis)
    write_json(directory / "control.json", {
        "schema": 1, "tokens": {name: secrets.token_urlsafe(32) for name in VALIDATORS},
    })
    return genesis


def family_keys(policy, retired):
    return {SUPPORTED_ALGORITHMS[name].family for name in policy["keys"]
            if SUPPORTED_ALGORITHMS[name].family not in retired}


def run_sequence(directory, sequence):
    started = time.monotonic_ns()
    genesis = initialize(directory)
    checks = []
    public = directory / "public"

    def check(name, condition):
        passed = bool(condition)
        checks.append({"name": name, "passed": passed})
        write_json(public / "progress.json", {"sequence": list(sequence), "checks": checks}, replace=True)
        if not passed:
            raise LedgerError(f"{sequence}: {name}")

    def confirm(receipt):
        if len(receipt["committed_nodes"]) < 3:
            raise LedgerError("transaction did not reach a quorum of validation processes")
        return receipt

    def single_family_refused(coordinator, family, target_retirement):
        chain, _ = coordinator.snapshot()
        before = (chain.height, chain.tip)
        algorithm = next(name for name in DEFAULT_ALGORITHMS if SUPPORTED_ALGORITHMS[name].family == family)
        transfer = chain.transaction("transfer", "alice", {"to": "bob", "amount": 313})
        retirement = chain.transaction("retire_family", "governance", {"family": target_retirement})

        def one_signature(identity, body):
            wallet = load_wallet(operations._wallet_path(directory, identity), chain.crypto)
            return {algorithm: chain.crypto.sign(wallet[algorithm], tx_message(body))}

        cases = (
            ("transfer", envelope(transfer, one_signature("alice", transfer))),
            ("governance", envelope(retirement, approvals={
                name: one_signature(name, retirement) for name in VALIDATORS[:3]
            })),
        )
        for label, candidate in cases:
            try:
                coordinator.submit(candidate)
            except LedgerError:
                rejected = True
            else:
                rejected = False
            current, _ = coordinator.snapshot()
            check(f"{family}: single-family {label} rejected without advancing history",
                  rejected and (current.height, current.tip) == before)

    def portfolio(chain, size):
        retired = chain.state["retired_families"]
        policies = [item["policy"] for item in chain.state["accounts"].values()]
        policies.extend(chain.state["validators"].values())
        return all(policy["threshold"] == 2 and len(family_keys(policy, retired)) == size for policy in policies)

    with LocalNetwork(directory) as network:
        coordinator = Coordinator(directory)
        check("reserve backend available and inactive at genesis",
              RESERVE in RESERVE_ALGORITHMS and RESERVE not in Ledger(genesis).active_algorithms)
        confirm(operations.transfer(directory, "alice", "bob", 23))
        first, second = sequence
        single_family_refused(coordinator, first, "lattice")
        confirm(operations.retire(directory, first))
        chain, _ = coordinator.snapshot()
        check("first retirement commits and temporarily leaves two-of-two policies",
              chain.state["retired_families"] == [first] and portfolio(chain, 2))
        confirm(operations.admit_reserve(directory, RESERVE))
        chain, _ = coordinator.snapshot()
        check("certified governance admits the real reserve before policy enrollment",
              RESERVE in chain.active_algorithms and portfolio(chain, 2))
        for account in ("alice", "bob"):
            confirm(operations.rotate(directory, account))
        for validator in VALIDATORS:
            confirm(operations.rotate_validator(directory, validator))
            network.stop_validator(validator)
            network.start_validator(validator)
            prefix, blocks = coordinator.snapshot()
            synchronized = coordinator.synchronize(prefix, blocks)
            check(f"{validator}: new credentials loaded and history reconciled on restart",
                  len(synchronized) == len(VALIDATORS))
        chain, _ = coordinator.snapshot()
        check("each account and validator now has two-of-three with the admitted family",
              portfolio(chain, 3) and all(
                  RESERVE in policy["keys"] for policy in (
                      chain.state["accounts"]["alice"]["policy"],
                      chain.state["accounts"]["bob"]["policy"], *chain.state["validators"].values(),
                  )
              ))
        confirm(operations.transfer(directory, "bob", "alice", 3))
        single_family_refused(coordinator, second, "hash-based" if second == "lattice" else "lattice")
        retirement = confirm(operations.retire(directory, second))
        certificate = retirement["block"]["certificate"]
        check("second retirement is certified with actual reserve signatures",
              len(certificate) >= 3 and all(RESERVE in bundle for bundle in certificate.values()))
        confirmation = confirm(operations.transfer(directory, "alice", "bob", 7))
        confirm_certificate = confirmation["block"]["certificate"]
        chain, blocks = coordinator.snapshot()
        check("reserve signs post-retirement consensus", len(confirm_certificate) >= 3
              and all(RESERVE in bundle for bundle in confirm_certificate.values()))
        check("stable account identities and total supply survive both retirements",
              set(chain.state["accounts"]) == {"alice", "bob"}
              and {name: item["balance"] for name, item in chain.state["accounts"].items()}
              == {"alice": 973, "bob": 27}
              and set(chain.state["retired_families"]) == set(sequence) and portfolio(chain, 2))
        expected = (chain.chain_id, chain.height, chain.tip, chain.state)
    archive = public / "ledger.jsonl"
    write_archive(archive, genesis, blocks)
    verified = verify_archive(archive, expected_chain_id=expected[0], expected_tip=expected[2])
    check("offline replay reproduces independently captured height, tip and state",
          (verified.chain_id, verified.height, verified.tip, verified.state) == expected)
    summary = {
        "status": "passed",
        "sequence": list(sequence),
        "chain_id": verified.chain_id,
        "height": verified.height,
        "tip": verified.tip,
        "checks": checks,
        "archive_bytes": archive.stat().st_size,
        "elapsed_ms": (time.monotonic_ns() - started) // 1_000_000,
        "reserve": RESERVE,
        "model": "isolated, classical single-family signing capability and intact hash, entropy and software primitives",
        "post_quantum_replacement_qualified": False,
    }
    write_json(public / "report.json", summary)
    return summary


def run(directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    results = [run_sequence(directory / (first + "--" + second), (first, second))
               for first, second in SEQUENCES]
    summary = {"status": "passed", "scenarios": results, "post_quantum_replacement_qualified": False}
    write_json(directory / "public-summary.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.directory), indent=2))


if __name__ == "__main__":
    main()
