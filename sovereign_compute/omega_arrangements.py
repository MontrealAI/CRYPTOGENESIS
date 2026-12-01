"""Voluntary productive service terms connected to existing native Job escrow."""

from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object

from . import native, native_sdk, omega_assets
from .workflow import Workbench


SCHEMA = "sovereign.omega-service-agreement.v1"


def validate(ledger, document, asset):
    _object(document, {"schema", "asset", "description", "input", "acceptance", "sponsor", "worker", "reviewer",
                       "arbiter", "job", "amount", "expires"}, "productive service arrangement")
    if document["schema"] != SCHEMA:
        raise LedgerError("unknown productive service terms")
    for key in ("asset", "description", "input", "acceptance"):
        native.commitment(document[key])
    for key in ("sponsor", "worker", "reviewer", "arbiter", "job"):
        _identifier(document[key], "agreement principal or Job")
    _integer(document["amount"], 1, label="agreed Job escrow")
    _integer(document["expires"], 1, label="agreed Job deadline")
    view = omega_assets.inspect(ledger, asset["contract"], asset["description"], account=document["worker"])
    if (view["id"], view["commitment"]) != (document["asset"], document["description"]):
        raise LedgerError("agreement differs from the certified productive asset")
    return view, digest("sovereign-omega-service-agreement-v1", document)


def commission(ledger, document, asset):
    view, commitment = validate(ledger, document, asset)
    if not view["principal"]["can_operate"] or view["qualification"] != "exact-settled-job":
        raise LedgerError("service commissioning requires a scoped right and certified qualification reference")
    licence = view["principal"]["licence"]
    needs_licence = (view["principal"]["id"] != view["owner_id"] or view["exclusive_operator_id"] is not None)
    if needs_licence and document["expires"] >= licence["expires"]:
        raise LedgerError("the operating permission must cover the agreed Job deadline")
    inputs = {key: document[key] for key in ("worker", "reviewer", "arbiter", "job", "amount", "expires")}
    return Workbench._prepare(ledger, document["sponsor"], "job_commission", {**inputs, "spec": commitment})


def receipt(ledger, document, asset):
    _, commitment = validate(ledger, document, asset)
    identity = document["job"]
    root = ledger.state_commitment()
    proof = native_sdk.record_proof(ledger, "jobs", identity)
    job = native_sdk.verify_record_proof(proof, root, "jobs", identity)
    if job["spec"] != commitment or any(job[k] != document[k] for k in
                                       ("sponsor", "worker", "reviewer", "arbiter", "amount", "expires")):
        raise LedgerError("certified Job differs from the exact agreement")
    return {"height": ledger.height, "root": root, "job": job,
            "settled_test_units": job["amount"] if job["status"] == "settled" else 0, "proof": proof}
