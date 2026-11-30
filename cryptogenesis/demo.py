"""End-to-end, real-signature four-process delivery experiment."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import platform
import time

from .archive import verify_archive, write_archive
from .codec import canonical
from .crypto import OpenSSLCrypto
from .lab import run_forgery_lab
from .ledger import LedgerError, envelope, tx_message
from .network import Coordinator, LocalNetwork, VALIDATORS, initialize
from .node import NodeError
from .operations import retire, rotate, transfer
from .wallet import load_wallet, read_json, sign_message, write_json


def source_manifest():
    root = Path(__file__).parent
    return {path.name: sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.iterdir()) if path.suffix in (".py", ".html", ".css", ".js")}


def run_demo(directory: Path):
    root = Path(directory)
    started = time.monotonic_ns()
    chain_id = initialize(root)
    crypto = OpenSSLCrypto()
    genesis = read_json(root / "genesis.json")
    wallets = {identity: load_wallet(root / "wallets" / f"{identity}.wallet.json", crypto)
               for identity in ("alice", "bob", *VALIDATORS)}
    lab = run_forgery_lab(genesis, wallets, crypto)
    checks = []

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        if not condition:
            raise NodeError(f"delivery experiment failed: {name}")

    check("all_isolated_forgery_controls_matched", lab["all_passed"])
    with LocalNetwork(root) as network:
        coordinator = Coordinator(root)
        first = transfer(root, "alice", "bob", 25)
        check("real_transfer_committed_by_four_processes", len(first["committed_nodes"]) == 4)
        network.stop_validator("validator-4")
        retirement = retire(root, "elliptic-curve")
        check("family_retirement_with_one_validator_offline", len(retirement["committed_nodes"]) == 3)
        migration = rotate(root, "alice")
        check("owner_migration_committed_with_surviving_families", len(migration["committed_nodes"]) == 3)
        transferred = transfer(root, "alice", "bob", 5)
        check("post_migration_transfer_committed", len(transferred["committed_nodes"]) == 3)

        ledger, blocks = coordinator.snapshot()
        body = ledger.transaction("transfer", "alice", {"to": "bob", "amount": 1})
        keys = load_wallet(root / "wallets" / "alice.wallet.json", crypto)
        pending_transaction = envelope(body, sign_message(crypto, keys, tx_message(body),
            retired=ledger.state["retired_families"], policy=ledger.state["accounts"]["alice"]["policy"]))
        network.stop_validator("validator-3")
        rejected = False
        try:
            coordinator.submit(pending_transaction)
        except (LedgerError, NodeError):
            rejected = True
        check("two_nodes_cannot_finalize_a_block", rejected)
        stopped, _ = coordinator.snapshot()
        check("insufficient_quorum_keeps_committed_height_unchanged", stopped.height == ledger.height)
        network.start_validator("validator-3")
        network.start_validator("validator-4")
        resumed = coordinator.submit(pending_transaction)
        check("exact_proposal_retry_reuses_durable_votes", len(resumed["committed_nodes"]) == 4)
        ledger, blocks = coordinator.snapshot()
        synced = coordinator.synchronize(ledger, blocks)
        check("restarted_validator_catches_up_to_identical_tip", len(synced) == 4 and all(
            state["height"] == ledger.height and state["tip"] == ledger.tip for state in synced.values()))
        check("balances_preserved_through_retirement_and_migration",
              ledger.state["accounts"]["alice"]["balance"] == 969 and ledger.state["accounts"]["bob"]["balance"] == 31)
        expected_tip = ledger.tip
    with LocalNetwork(root):
        restarted, restarted_blocks = Coordinator(root).snapshot()
        synced = Coordinator(root).synchronize(restarted, restarted_blocks)
        check("all_processes_recover_from_durable_storage", restarted.tip == expected_tip and len(synced) == 4)

    public = root / "public"
    write_archive(public / "ledger.jsonl", genesis, blocks)
    checkpoint = {"schema": 1, "chain_id": chain_id, "height": ledger.height, "block_id": ledger.tip}
    write_json(public / "checkpoint.json", checkpoint)
    verified = verify_archive(public / "ledger.jsonl", expected_chain_id=chain_id, expected_tip=expected_tip, checkpoint=checkpoint)
    check("public_archive_replays_all_real_signatures_and_transitions", verified.tip == ledger.tip)
    mismatch = dict(checkpoint, block_id="0" * 96 + ":" + "0" * 96)
    refused = False
    try:
        verify_archive(public / "ledger.jsonl", checkpoint=mismatch)
    except NodeError:
        refused = True
    check("mismatched_external_checkpoint_rejected", refused)
    manifest = source_manifest()
    report = {
        "schema": "cryptogenesis.delivery-report.v1", "version": "0.1.0",
        "status": "passed" if lab["all_passed"] and all(item["passed"] for item in checks) else "failed",
        "environment": {"python": platform.python_version(), "platform": platform.system(), "openssl": crypto.version},
        "duration_ms": (time.monotonic_ns() - started) // 1_000_000,
        "network": {"validator_processes": 4, "certificate_quorum": 3, "final_height": ledger.height,
                    "chain_id": chain_id, "final_tip": ledger.tip, "retired_families": ledger.state["retired_families"],
                    "balances": {name: item["balance"] for name, item in ledger.state["accounts"].items()}},
        "checks": checks, "forgery_lab": lab, "source_files_sha256": manifest,
        "source_manifest_sha256": sha256(canonical(manifest)).hexdigest(),
        "limits": ["Experimental local network; no independent audit or real assets.",
                   "Coordinated quorum with durable single-vote locks; no BFT view-change/liveness protocol.",
                   "Simulated family forgeries are isolated from real validator processes.",
                   "Retirement tightens authorization to two active families; it does not invent a third.",
                   "Recent independently trusted checkpoints are required against historical-authority decay.",
                   "The generated checkpoint becomes a trust anchor only when separately trusted and retained.",
                   "No arbitrary-superintelligence resilience or autonomous research superiority established."]}
    write_json(public / "report.json", report)
    return report
