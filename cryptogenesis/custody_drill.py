"""Rehearse offline custody and incident recovery on a disposable four-validator chain."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import multiprocessing
from pathlib import Path
import secrets
import shutil
import tempfile
import time

from . import custody, governance
from .archive import verify_archive, write_archive
from .backup import backup_wallet, restore_wallet
from .crypto import DEFAULT_ALGORITHMS, OpenSSLCrypto
from .ledger import Ledger, LedgerError, envelope, make_genesis, make_policy, tx_message
from .network import Coordinator, VALIDATORS
from .node import NodeError, serve_node
from .wallet import load_wallet, new_keys, read_json, save_wallet, write_json

SURVIVORS = ("ml-dsa-65", "slh-dsa-sha2-128f")
RETIRED = "elliptic-curve"


def _create_signers(directory, crypto, algorithms):
    paths, public = {}, {}
    for algorithm in algorithms:
        keys = new_keys(crypto, (algorithm,))
        wallet = directory / algorithm / "key.wallet.json"
        save_wallet(wallet, keys)
        paths[algorithm] = wallet
        public[algorithm] = keys[algorithm].public_key
    return paths, public


@contextmanager
def _validator_processes(root, genesis, wallets, tokens):
    context = multiprocessing.get_context("spawn")
    processes, endpoints = [], {}
    try:
        for identity, wallet in wallets.items():
            home = root / identity
            write_json(home / "genesis.json", genesis)
            write_json(home / "control.json", {"schema": 1, "tokens": {identity: tokens[identity]}})
            save_wallet(home / "wallets" / f"{identity}.wallet.json", wallet)
            ready = home / "ready.json"
            process = context.Process(target=serve_node, args=(str(home), identity, 0, str(ready)), daemon=True)
            process.start()
            processes.append(process)
            deadline = time.monotonic() + 15
            while not ready.is_file():
                if not process.is_alive() or time.monotonic() >= deadline:
                    raise NodeError("a custody-rehearsal validator failed to start")
                time.sleep(0.05)
            endpoints[identity] = read_json(ready)["url"]
        yield endpoints
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            process.join(5)
            if process.is_alive():
                process.kill()
                process.join(5)


def _signed(ledger, request, signing_wallets, proof_wallets=None):
    approved = custody.inspect_request(ledger, request)["request_id"]
    fragments = [custody.sign_request(ledger, request, approved, path, algorithm)
                 for algorithm, path in signing_wallets.items()]
    if proof_wallets:
        fragments.extend(custody.sign_request(ledger, request, approved, path, algorithm, purpose="proof")
                         for algorithm, path in proof_wallets.items())
    return custody.combine_fragments(ledger, request, approved, fragments)


def _rejected(operation, errors):
    try:
        operation()
    except errors:
        return True
    return False


def _hardware_observation():
    tools = ("pkcs11-tool", "p11tool", "tpm2_getcap", "ykman")
    return {
        "verdict": "NOT VERIFIED",
        "tools_present": [name for name in tools if shutil.which(name)],
        "tpm_device_node_present": any(Path("/dev").glob("tpm*")),
        "hardware_signatures_exercised": False,
    }


def _run(root, archive_output):
    started = time.monotonic()
    crypto = OpenSSLCrypto()
    validators = {identity: new_keys(crypto) for identity in VALIDATORS}
    spending, spending_public = _create_signers(root / "offline" / "spending", crypto, DEFAULT_ALGORITHMS)
    recovery, recovery_public = _create_signers(root / "offline" / "recovery", crypto, DEFAULT_ALGORITHMS)
    replacement, replacement_public = _create_signers(root / "offline" / "replacement", crypto, SURVIVORS)
    _, recipient = _create_signers(root / "offline" / "recipient", crypto, DEFAULT_ALGORITHMS)
    genesis = make_genesis(
        {"alice": {"policy": make_policy(spending_public), "balance": 100},
         "bob": {"policy": make_policy(recipient), "balance": 0}},
        {identity: make_policy(wallet.values()) for identity, wallet in validators.items()},
        "CRYPTOGENESIS disposable valueless custody rehearsal", survivor_only_retirement=True,
    )
    coordinator = root / "coordinator"
    tokens = {identity: secrets.token_urlsafe(32) for identity in validators}
    write_json(coordinator / "genesis.json", genesis)
    write_json(coordinator / "control.json", {"schema": 1, "tokens": tokens})
    checks = {}

    def check(name, passed):
        checks[name] = bool(passed)
        if not passed:
            raise ValueError(f"custody check failed: {name}")

    def snapshot(controller, label):
        ledger, blocks = controller.snapshot()
        path = root / "public" / f"{label}.jsonl"
        write_archive(path, ledger.genesis, blocks)
        return custody.load_pinned_history(path, ledger.chain_id, ledger.tip)

    def finalize(controller, transaction):
        receipt = controller.submit(transaction)
        check(f"all_validators_confirmed_height_{receipt['height']}", receipt["delivery_complete"]
              and len(receipt["certificate_validators"]) == len(validators))

    with _validator_processes(root / "nodes", genesis, validators, tokens) as endpoints:
        write_json(coordinator / "endpoints.json", endpoints)
        controller = Coordinator(coordinator)
        initial = snapshot(controller, "genesis")
        check("separate_validator_and_account_signing_directories",
              not (coordinator / "wallets").exists() and all(
                  {item.name for item in (root / "nodes" / identity / "wallets").iterdir()} == {f"{identity}.wallet.json"}
                  for identity in validators
              ))
        check("single_key_files_generated_independently",
              len(set(spending_public.values()) | set(recovery_public.values()) | set(replacement_public.values()))
              == len(spending) + len(recovery) + len(replacement))
        tx = custody.prepare_request(initial, "transfer", "alice", {"to": "bob", "amount": 8})
        finalize(controller, _signed(initial, tx, {name: spending[name] for name in DEFAULT_ALGORITHMS[:2]}))
        funded = snapshot(controller, "funded")
        tx = custody.prepare_request(funded, "set_recovery", "alice", {"policy": make_policy(recovery_public)})
        finalize(controller, _signed(funded, tx, {name: spending[name] for name in DEFAULT_ALGORITHMS[:2]}, recovery))
        enrolled = snapshot(controller, "enrolled")
        check("recovery_credentials_enrolled_before_incident",
              enrolled.state["accounts"]["alice"]["recovery"]["keys"] == recovery_public)

        # In this disposable fixture only, remove the live recovery copy to
        # require an authenticated restoration from backup media later.
        backup = root / "media" / "hash-based.backup.json"
        password = secrets.token_urlsafe(32)
        lost = recovery.pop(SURVIVORS[1])
        backup_wallet(lost, backup, password)
        lost.unlink()
        original_spending, unavailable = root / "offline" / "spending", root / "pre-incident-custodian"
        original_spending.rename(unavailable)
        dormant_spending = {name: unavailable / path.relative_to(original_spending) for name, path in spending.items()}
        check("incident_operators_have_no_spending_keys_and_only_one_surviving_recovery_file",
              not any(path.exists() for path in spending.values()) and not lost.exists()
              and sum(key in recovery for key in SURVIVORS) == 1)

        retirement = governance.prepare_request(enrolled, "retire_family", {"family": RETIRED})
        approved = governance.inspect_request(enrolled, retirement)["request_id"]
        fragments = [
            governance.sign_request(enrolled, retirement, approved,
                                    root / "nodes" / identity / "wallets" / f"{identity}.wallet.json",
                                    identity, algorithm)
            for identity in tuple(validators)[:enrolled.quorum] for algorithm in SURVIVORS
        ]
        retired = governance.combine_fragments(enrolled, retirement, approved, fragments)
        finalize(controller, retired)
        degraded = snapshot(controller, "degraded")
        check("retirement_requires_both_surviving_families",
              degraded.state["retired_families"] == [RETIRED] and degraded.active_algorithms == SURVIVORS)

        tx = custody.prepare_request(degraded, "recover", "alice",
                                     {"policy": make_policy(replacement_public, version=2)})
        approved = custody.inspect_request(degraded, tx)["request_id"]
        check("retired_recovery_family_cannot_sign_new_intent", _rejected(
            lambda: custody.sign_request(degraded, tx, approved, recovery["ed25519"], "ed25519"),
            (custody.CustodyError,),
        ))
        check("single_surviving_recovery_file_cannot_authorize",
              _rejected(lambda: _signed(degraded, tx, {SURVIVORS[0]: recovery[SURVIVORS[0]]}, replacement),
                        (LedgerError,)))
        restored = root / "restored-media" / "key.wallet.json"
        check("wrong_backup_passphrase_rejected_without_writing_secret",
              _rejected(lambda: restore_wallet(backup, restored, secrets.token_urlsafe(32)), (ValueError,))
              and not restored.exists())
        restore_wallet(backup, restored, password)
        del password
        recovery[SURVIVORS[1]] = restored
        check("backup_restores_the_exact_enrolled_key", load_wallet(restored, crypto)[SURVIVORS[1]].public_key
              == recovery_public[SURVIVORS[1]])
        recovery_tx = _signed(degraded, tx, {name: recovery[name] for name in SURVIVORS}, replacement)
        finalize(controller, recovery_tx)
        recovered = snapshot(controller, "recovered")
        account = recovered.state["accounts"]["alice"]
        check("recovery_consumes_authority_and_preserves_account_identity_and_balance",
              account["balance"] == 92 and "recovery" not in account
              and account["policy"]["version"] == 2 and account["policy"]["keys"] == replacement_public)
        check("old_recovery_transaction_cannot_be_replayed",
              _rejected(lambda: recovered.prepare_block([recovery_tx]), (LedgerError,)))

        tx = custody.prepare_request(recovered, "transfer", "alice", {"to": "bob", "amount": 9})
        body = tx["transaction"]
        former = {algorithm: crypto.sign(load_wallet(dormant_spending[algorithm], crypto)[algorithm], tx_message(body))
                  for algorithm in SURVIVORS}
        check("former_spending_key_cannot_spend_from_recovered_account",
              _rejected(lambda: recovered.prepare_block([envelope(body, former)]), (LedgerError,)))
        finalize(controller, _signed(recovered, tx, replacement))
        latest, blocks = controller.snapshot()
        out = archive_output if archive_output is not None else root / "public" / "final.jsonl"
        write_archive(out, latest.genesis, blocks)
        replay = verify_archive(out, expected_chain_id=initial.chain_id, expected_tip=latest.tip)
        balances = {identity: row["balance"] for identity, row in replay.state["accounts"].items()}
        check("offline_replay_matches_live_final_state", replay.height == 5 and replay.state == latest.state
              and balances == {"alice": 83, "bob": 17})
        return {
            "status": "passed", "validator_processes": len(validators), "height": replay.height,
            "certified_tip": replay.tip, "chain_id": replay.chain_id, "balances": balances,
            "checks": checks, "wall_ms": int((time.monotonic() - started) * 1000),
            "hardware": _hardware_observation(),
            "scope": "Separate local filesystem roles and loopback validator processes on one test host; all keys disposable",
        }


def run(archive_output=None):
    """Use private temporary custody material and retain only public evidence."""
    with tempfile.TemporaryDirectory(prefix="cryptogenesis-custody-drill-") as folder:
        return _run(Path(folder), archive_output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="new public JSON report path")
    parser.add_argument("--archive", type=Path, help="new path for the independently replayed public archive")
    args = parser.parse_args(argv)
    try:
        outputs = [path.resolve() for path in (args.output, args.archive) if path is not None]
        if len(set(outputs)) != len(outputs) or any(path.exists() or path.is_symlink()
                                                    for path in (args.output, args.archive) if path is not None):
            raise ValueError("choose distinct new paths for custody evidence")
        report = run(args.archive)
        if args.output is None:
            print(json.dumps(report, indent=2, sort_keys=True))
        else:
            write_json(args.output, report)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Custody rehearsal stopped: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
