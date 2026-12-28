"""Report the gap between a successful disposable rehearsal and #351."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "qualification" / "v888_evidence"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import REQUIRED, require, unique
from build_authority import INSTALLED_TEST
from qualify_ipfs import KUBO_VERSION

# Short descriptions of evidence still required on the commissioned installation.
GAPS = {
    "constitution.allocation": "Reconstruct approved balances independently from the enrolled genesis.",
    "constitution.conservation": "Reconcile issuance, payments and fees through actual recovery.",
    "constitution.authority": "Authenticate adoption and demonstrate enforcement of the exact approved instrument.",
    "constitution.succession": "Review eligibility, conflicts and outstanding obligations through a lawful handover.",
    "resilience.migration": "Independently reproduce a governed change of verification technology.",
    "resilience.downgrade": "Reject new actions under retired verification policy across active implementations.",
    "resilience.incident": "Time suspension, containment and approved restart against predefined deadlines.",
    "resilience.replay": "Replay the installed history under the actual policy in force at each height.",
    "operations.custody": "Restore independently, fence every former signer and demonstrate exclusive signing.",
    "operations.renewal": "Observe consecutive renewals in real time with both Founder computers offline.",
    "operations.replacement": "Replace a host offline from Founder hardware and reconcile pending and final journals.",
    "operations.shutdown": "Exercise manual and automatic STOP, verify cleanup, retained state and zero incremental cost.",
    "node.bootstrap": "Authenticate the release, image provenance, genesis and clean host installation.",
    "node.finality": "Reproduce native quorum and insufficient-vote refusal across commissioned validator hosts.",
    "node.partition": "Disconnect actual peers, observe safety and reconcile a single history after rejoin.",
    "node.archive": "Restore from a separately administered archive with the primary gateway withdrawn.",
    "wallet.english": "Complete discovery, live watch, grant, send and verification over trusted English HTTPS.",
    "wallet.french": "Complete discovery, live watch, grant, send and verification over trusted French HTTPS.",
    "wallet.recovery": "Recover the same wallet and receipt on another physical device across witness renewal.",
    "wallet.duplicates": "Lose a real response and reconcile the original nonce and receipt exactly once.",
    "settlement.native": "Reconcile a commissioned TEST receipt, balances and fees.",
    "settlement.independent": "Obtain separate browser and clean native operator readbacks.",
    "settlement.isolation": "Demonstrate identity and history separation from actual Community and SOV records.",
    "settlement.continuity": "Verify the original receipt after executable upgrade and infrastructure replacement.",
    "productivity.baseline": "Preregister task, units, comparison, accuracy, failure treatment and acceptance threshold.",
    "productivity.outcome": "Obtain independent acceptance of measured useful output.",
    "productivity.cost": "Reconcile energy, compute, materials, labour and failed attempts.",
    "productivity.rights": "Establish rights, consent and authorized reinvestment.",
    "productivity.replication": "Replicate independently and publish uncertainty and negative results.",
}


def recovery_regression(trial):
    """Local regression threshold only. Unattended service needs independent evidence."""
    require(type(trial["height"]) is int and type(trial["restarts"]) is int)
    require(trial["backend"] == "EVP" and trial["height"] >= 122)
    rows = trial["rolling_recovery"]
    expected = range(10, trial["height"]-1, 10)
    require(len(rows) == len(expected) and trial["restarts"] == len(rows)+1)
    require(all(type(row[k]) is int for row in rows
                for k in ("stopped_height", "offline_final_height", "rejoined_height")))
    require(all(row["stopped_height"] == h for row, h in zip(rows, expected, strict=True)))
    require({r["seat"] for r in rows} == {f"seat-{i}" for i in range(4)})
    gaps = trial["finality_gaps_ms"]
    require(len(gaps) == trial["height"] and all(type(g) is int and g >= 0 for g in gaps))
    require(type(trial["max_finality_gap_ms"]) is int)
    require(max(gaps) == trial["max_finality_gap_ms"] < 91000)
    # peer_trial records the entire partition in the fifth finality gap.
    # The elapsed clock is truncated to seconds, each gap rounded to ms.
    require(type(trial.get("seconds")) is int and type(trial.get("partition_pause_ms")) is int)
    require(8000 <= trial["partition_pause_ms"] <= gaps[4])
    require(2 * sum(gaps) < 2000 * (trial["seconds"] + 1) + len(gaps))
    for row in rows:
        h = row["stopped_height"]
        # The producer appends a final payment after each completed drill.
        require(h + 2 < trial["height"])
        require(row["seat"] == ("seat-0", "seat-2", "seat-1", "seat-3")[(h // 10 - 1) % 4])
        require(row["offline_final_height"] == h+1 and row["rejoined_height"] == h+2)
        require(all(type(row[k]) is int and 0 <= row[k] < 91000 for k in (
            "stop_ms", "offline_payment_ms", "boot_ms", "catchup_observed_ms")))
        # Independent rounding can move either comparison by one ms.
        # The stop and offline payment finish before H+1. Rejoin timing
        # starts after that finality and ends before the H+3 payment.
        require(row["stop_ms"] + row["offline_payment_ms"] <= gaps[h] + 1)
        require(row["catchup_observed_ms"] <= gaps[h+1] + gaps[h+2] + 1)
        require(row["catchup_observed_ms"] >= row["boot_ms"])
        require(row["stop_ms"] + row["offline_payment_ms"] + row["catchup_observed_ms"] < 91000)


def required_fields(record, **expected):
    """Compare only stable outcomes. Python arithmetic equality accepts True and 1.0 as 1."""
    require(type(record) is dict)
    for name, value in expected.items():
        actual = record.get(name)
        if type(actual) is not type(value) or actual != value:
            raise ValueError(f"missing or inconsistent rehearsal field: {name}")


def integrated_recovery(data):
    """Cross-check both lanes of the combined job, never grant authority."""
    required_fields(
        data, schema="sovereign.constitutional-testnet.native-rehearsal.v888.1",
        native_variant_sha256=INSTALLED_TEST, operational_keys_exported=False, native_finality="3-of-4",
        native_test_payments=3, supply_atoms={"constitutional_fixture": "1000000000000000000",
                                             "community_comparison": "10000"},
        wallet_encrypted_restore="2/2 PASS", receipt_verification="2/2 PASS",
        keyless_cold_node_restore="2/2 PASS", duplicate_payment="2/2 REFUSED",
        cross_network_handoff_payment_store_pin_proof_receipt="12/12 REFUSED")
    register = Path(__file__).with_name("constitution-parity-register.json")
    required_fields(data.get("native_authority_drill"),
                    register_sha256=hashlib.sha256(register.read_bytes()).hexdigest())
    required_fields(data.get("integrated_recovery"), fresh_observer_processes=2,
                    cold_ipfs_observers=2, origin_offline=True, restored_wallet_packets=2,
                    live_qualification="HOLD", authorization="NONE")
    required_fields(data.get("browser_module_qualification"), native_profiles=2,
                    witnessed_balance_checks=4, verified_receipts=2, precise_asset_display="2/2 PASS",
                    invalid_or_cross_network_inputs_refused=18, public_deployment=False,
                    financial_activation=False)
    required_fields(data.get("browser_ui_qualification"), verified_receipts=4,
                    languages=["en-CA", "fr-CA"], cross_network_receipt_or_profile_refusals=6,
                    public_deployment=False, browser_signing_or_recovery="NOT TESTED")
    required_fields(data.get("ipfs_peer_qualification"), kubo_version=KUBO_VERSION,
                    exact_car_cid_rebuild="PASS", fresh_reader_after_origin_loss="PASS",
                    cold_replica_restart="PASS", native_replays=2, public_deployment=False)
    required_fields(data.get("elapsed_trial"), independent_custody=False, live_qualification="HOLD")


def report(raw, revision):
    data = json.loads(raw, object_pairs_hook=unique)
    require(set(GAPS) == REQUIRED and len(REQUIRED) == 29)
    require(data["source_revision"] == revision and data["public_launch"] is False
            and data["financial_activation"] is False and data["constitutional_authority"] == "HOLD")
    integrated_recovery(data)
    authority = data["native_authority_drill"]
    require(all(type(authority[k]) is int for k in (
        "height", "generation", "inherited_spend_atoms", "rejected_geneses", "refused_actions",
        "rejoined_height", "audited_witness_transitions", "tls_loopback_processes", "partition_ms",
        "validator_restarts")))
    require(authority["release_decision_fixture"] == revision and authority["height"] == 7
            and authority["generation"] == 2 and authority["inherited_spend_atoms"] == 109
            and authority["rejected_geneses"] == 9 and authority["refused_actions"] == 7
            and authority["two_vote_handover_refused"] is True and authority["rejoined_height"] == 7
            and authority["audited_witness_transitions"] == 2 and authority["witness_clock"] == "synthetic"
            and authority["disposable_wallet_process_replacement"] is True
            and authority["local_lock_contention_refused"] is True
            and authority["independent_custody"] == "UNPROVEN"
            and authority["adoption"] is False and authority["real_deployment"] is False)
    trial = data["elapsed_trial"]
    recovery_regression(trial)
    require(trial["seconds"] >= 120 and trial["replayed"] is True and trial["restarts"] >= 1
            and trial["height"] >= 8 and trial["partition_pause_ms"] >= 8000
            and authority["tls_loopback_processes"] == 4 and authority["partition_ms"] >= 8000
            and authority["validator_restarts"] == 1 and authority["duplicate_intake_reconciled"] is True)
    return {"commit": revision, "lab_receipt_sha256": hashlib.sha256(raw).hexdigest(),
            "scope": "isolated candidate only", "accepted_live_cases": 0,
            "live_hours_evidenced": 0, "authorization": "NONE", "live_qualification": "HOLD",
            "outstanding": GAPS}


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1]).read_bytes(), os.environ["EXPECTED_HEAD"]),
                     indent=2, sort_keys=True))
