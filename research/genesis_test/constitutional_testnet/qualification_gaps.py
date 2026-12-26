"""Report the gap between a successful disposable rehearsal and #351."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "qualification" / "v888_evidence"))
from inventory import REQUIRED, require, unique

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
    require(trial["backend"] == "EVP" and trial["height"] >= 122)
    rows = trial["rolling_recovery"]
    expected = list(range(10, trial["height"]-1, 10))
    require([r["stopped_height"] for r in rows] == expected and trial["restarts"] == len(rows)+1)
    require({r["seat"] for r in rows} == {f"seat-{i}" for i in range(4)})
    gaps = trial["finality_gaps_ms"]
    require(len(gaps) == trial["height"] and all(type(g) is int and g >= 0 for g in gaps))
    require(max(gaps) == trial["max_finality_gap_ms"] < 91000)
    for row in rows:
        h = row["stopped_height"]
        require(row["offline_final_height"] == h+1 and row["rejoined_height"] == h+2)
        require(all(type(row[k]) is int and 0 <= row[k] < 91000 for k in (
            "stop_ms", "offline_payment_ms", "boot_ms", "catchup_observed_ms")))
        require(row["catchup_observed_ms"] >= row["boot_ms"])
        require(row["stop_ms"] + row["offline_payment_ms"] + row["catchup_observed_ms"] < 91000)


def report(raw, revision):
    data = json.loads(raw, object_pairs_hook=unique)
    require(set(GAPS) == REQUIRED and len(REQUIRED) == 29)
    require(data["source_revision"] == revision and data["public_launch"] is False
            and data["financial_activation"] is False and data["constitutional_authority"] == "HOLD")
    authority = data["native_authority_drill"]
    require(authority["release_decision_fixture"] == revision and authority["height"] == 7
            and authority["generation"] == 2 and authority["inherited_spend_atoms"] == 109
            and authority["rejected_geneses"] == 9 and authority["refused_actions"] == 7
            and authority["two_vote_handover_refused"] is True and authority["rejoined_height"] == 7
            and authority["audited_witness_transitions"] == 2 and authority["witness_clock"] == "synthetic"
            and authority["disposable_wallet_process_replacement"] is True
            and authority["local_lock_contention_refused"] is True
            and authority["independent_custody"] == "UNPROVEN"
            and authority["adoption"] is False and authority["real_deployment"] is False)
    require(data["integrated_recovery"]["fresh_observer_processes"] == 2
            and data["integrated_recovery"]["origin_offline"] is True
            and data["browser_ui_qualification"]["verified_receipts"] == 4
            and data["ipfs_peer_qualification"]["exact_car_cid_rebuild"] == "PASS")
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
