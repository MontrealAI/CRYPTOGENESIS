"""Reconstruct and reconcile native Job payments from an exact certified archive."""

from argparse import ArgumentParser
from pathlib import Path

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet import read_json, write_json

from . import ordinary_job_archive
from . import native_sdk, omega_assets, proof_bundle


def audit(history):
    ledger = history.ledger
    observed = {}
    for block in history.blocks:
        for transaction in block["body"]["transactions"]:
            body = transaction["body"]
            if body["kind"] != "compute" or body["payload"]["action"] not in ("job_settle", "job_refund", "job_cancel"):
                continue
            job = body["payload"]["input"]["job"]
            if job in observed:
                raise LedgerError("multiple terminal transactions for the same native Job")
            observed[job] = {"transaction": transaction_id(transaction), "height": block["body"]["height"],
                             "action": body["payload"]["action"]}
    records = ordinary_job_archive.records(ledger.state["compute"])
    rows = []
    for identity, record in sorted(records.items()):
        outcome = observed.get(identity)
        terminal = record["status"] in ("settled", "refunded")
        if terminal != (outcome is not None) or (terminal and record["escrow"] != 0):
            raise LedgerError("certified Job escrow differs from its archive resolution")
        if outcome and (record["status"] == "settled") != (outcome["action"] == "job_settle"):
            raise LedgerError("certified terminal phase differs from its signed transaction")
        rows.append({"job": identity, "sponsor": record["sponsor"], "worker": record["worker"],
                     "status": record["status"], "amount": record["amount"], "escrow": record["escrow"], "resolution": outcome})
    if not set(observed) <= records.keys():
        raise LedgerError("settlement history has an unknown Job")
    return {"schema": "sovereign.omega-escrow-audit.v1", "chain": ledger.chain_id, "height": ledger.height,
            "tip": ledger.tip, "root": ledger.state_commitment(), "records": rows,
            "settled_test_units": sum(row["amount"] for row in rows if row["status"] == "settled")}


def run_authorized(authority, contract, description, account, receipt, artifact, source):
    """Run the enrolled instrument after a fresh native operating receipt."""
    view = omega_assets.inspect(authority, contract, description, account=account)
    principal = view["principal"]
    if not principal["can_operate"] or view["qualification"] != "exact-settled-job":
        raise LedgerError("this service requires current operating permission and its qualification reference")
    root = authority.state_commitment()
    evidence = native_sdk.record_proof(authority, "receipts", receipt)
    certified = native_sdk.verify_record_proof(evidence, root, "receipts", receipt)
    event = {"contract": contract, "kind": omega_assets.OPS["operate"],
             "values": [principal["id"], principal["operation_sequence"]]}
    capability = {"contract": contract, "kind": 8, "values": [principal["operation_sequence"], 1]}
    if (certified["status"] != "committed" or certified["height"] != authority.height
            or event not in certified["events"] or capability not in certified["events"]):
        raise LedgerError("service requires the selected principal's fresh operating receipt")
    pinned = omega_assets.artifact_commitment(Path(__file__))
    if description["implementation"] != pinned or omega_assets.artifact_commitment(artifact) != pinned:
        raise LedgerError("asset bytes differ from the installed reviewable instrument")
    return audit(source)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("pins", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    result = audit(proof_bundle.verified_history(args.history, read_json(args.pins)))
    if args.output:
        write_json(args.output, result)
    else:
        print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
