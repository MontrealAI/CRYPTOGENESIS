"""Public wallet handoffs, deterministic review and authenticated application records."""

from copy import deepcopy
import re

from cryptogenesis import state_pages, state_proof
from cryptogenesis.sdk import fee_sponsor_reference
from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError, _identifier, _object, envelope

from . import native


HANDOFF = "sovereign.native-compute-proposal.v1"
PROOF = "sovereign.native-compute-record.v1"
MAX_HANDOFF = 64 * 1024


def simulate(ledger, body):
    """Simulate at an already verified head, on a copy without signing or submitting."""
    expected = ledger.transaction("compute", body["actor"], body["payload"],
                                  valid_for=body["valid_until"] - ledger.height)
    if body != expected:
        raise LedgerError("Compute simulation requires an exact current native intent")
    scratch = ledger.state
    receipt = native.apply(ledger, scratch, envelope(body), ledger.height + 1, charge=False)
    state_pages.index(scratch)
    return {"head": ledger.tip, "height": ledger.height, "chain_id": ledger.chain_id,
            "input": review_data(body["payload"]), "execution": receipt}


def review_data(payload):
    data = deepcopy(payload["input"])
    if "module" in data:
        data["module"] = digest("sovereign-compute-module-v1", data["module"])
    result = {"action": payload["action"], "fee": payload["fee"], "input": data}
    if "fee_sponsor" in payload:
        result["fee_sponsor"] = deepcopy(payload["fee_sponsor"])
    return result


def proposal(ledger, actor, action, inputs, *, fee_sponsor=None):
    terms = {"action": action, "input": inputs}
    if fee_sponsor is not None:
        terms["fee_sponsor"] = fee_sponsor_reference(ledger, fee_sponsor)
    payload = ledger.transaction("compute", actor, terms)["payload"]
    return {"schema": HANDOFF, "chain_id": ledger.chain_id, "actor": actor, "payload": payload}


def read_proposal(ledger, selected_account, value):
    _object(value, {"schema", "chain_id", "actor", "payload"}, "Compute wallet proposal")
    _identifier(selected_account, "selected wallet account")
    if (value["schema"] != HANDOFF or value["actor"] != selected_account
            or value["chain_id"] != ledger.chain_id):
        raise LedgerError("Compute proposal differs from the selected account or chain")
    payload = _object(value["payload"], label="Compute wallet payload")
    fields = {"action", "input", "fee"}
    if "fee_sponsor" in payload:
        fields.add("fee_sponsor")
    _object(payload, fields, "Compute wallet payload")
    return deepcopy(payload)


def record_proof(ledger, section, key):
    if section == "accounts":
        raise LedgerError("choose an application record section")
    return state_proof.record_proof(ledger, section, key, PROOF)


def verify_record_proof(proof, trusted_root, section, key):
    if section == "accounts":
        raise LedgerError("choose an application record section")
    return state_proof.verify_record_proof(proof, native.commitment(trusted_root), section, key, PROOF)


def inspect_application(ledger, section, key):
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}", key):
        raise LedgerError("enter a canonical application record ID")
    proof = record_proof(ledger, section, key)
    root = ledger.state_commitment()
    record = verify_record_proof(proof, root, section, key)
    if section == "contracts":
        record.pop("module")
    return {"height": ledger.height, "tip": ledger.tip, "state_root": root, "record": record}
