"""Public wallet handoffs, deterministic review and authenticated application records."""

from copy import deepcopy
import re

from cryptogenesis import certified_time, evm_storage_tree, state_pages, state_proof
from cryptogenesis.sdk import fee_sponsor_reference
from cryptogenesis.codec import digest, loads
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object, envelope

from . import evm, native, prague_client


HANDOFF = "sovereign.native-compute-proposal.v1"
ETHEREUM_CALL_HANDOFF = "sovereign.ethereum-call-handoff.v1"
PROOF = "sovereign.native-compute-record.v1"
STORAGE_PROOF = "sovereign.native-prague-slot-proof.v1"
MAX_HANDOFF = 64 * 1024
MAX_PRAGUE_DOCUMENT = 128 * 1024


def wallet_document(document):
    if type(document) is not str or len(document) > MAX_PRAGUE_DOCUMENT:
        raise LedgerError("choose a bounded Compute proposal")
    value = loads(document)
    if len(document) > MAX_HANDOFF and _object(value, label="wallet handoff").get("schema") != ETHEREUM_CALL_HANDOFF:
        payload = _object(_object(value, label="wallet handoff").get("payload"), label="wallet payload")
        if not isinstance(payload.get("action"), str) or payload["action"] not in evm.ACTIONS:
            raise LedgerError("choose a bounded Compute proposal")
    return value


def simulate(ledger, body):
    """Simulate at an already verified head, on a copy without signing or submitting."""
    expected = ledger.transaction("compute", body["actor"], body["payload"],
                                  valid_for=body["valid_until"] - ledger.height)
    if body != expected:
        raise LedgerError("Compute simulation requires an exact current native intent")
    scratch = ledger.state
    height = ledger.height + 1
    review = review_data(body["payload"])
    projected = certified_time.preview_intent_time(ledger, body)
    if projected is not None:
        timestamp, slot = projected
        if timestamp != scratch[certified_time.FIELD]["timestamp"]:
            review["evm_preview_time"] = {"height": height, "timestamp": timestamp, "slot": slot}
        scratch[certified_time.FIELD] = ledger._block_time(timestamp, slot, height)
    receipt = native.apply(ledger, scratch, envelope(body), height, charge=False)
    state_pages.index(scratch)
    if receipt["status"] == "committed" and receipt["action"] in ("deploy", "upgrade"):
        target = scratch["compute"]["contracts"][str(body["payload"]["input"]["contract"])]
        if "runtime" in target:
            review["resulting_contract"] = {"code": target["code"], "runtime": target["runtime"], "epoch": target["epoch"]}
    if receipt["status"] == "committed" and receipt["action"] == "capital_reinvest":
        from . import omega_capital
        job = scratch["compute"]["jobs"][omega_capital.job_id(body["payload"]["input"]["purchase"])]
        basis = job["capital"]
        review["capital"] = {**omega_capital.accounting(basis, job["amount"]),
                             "prior_seller_fees": str(basis["sale_fee_units"] + sum(basis["fees"].values())),
                             "expenses": str(basis["expenses_units"]), "refund_reserve": str(basis["refund_reserve_units"])}
    return {"head": ledger.tip, "height": ledger.height, "chain_id": ledger.chain_id,
            "input": review, "execution": receipt}


def review_data(payload):
    data = deepcopy(payload["input"])
    if "module" in data:
        data["module"] = digest("sovereign-compute-module-v1", data["module"])
    result = {"action": payload["action"], "fee": payload["fee"], "input": data}
    if "fee_sponsor" in payload:
        result["fee_sponsor"] = deepcopy(payload["fee_sponsor"])
    return result


def proposal(ledger, actor, action, inputs, *, fee_sponsor=None):
    if type(action) is str and action in evm.ACTIONS:
        profile = (ledger.compute_config() or {}).get("evm")
        if profile in prague_client.PROFILES and profile != evm.PROFILE:
            inputs = {"runtime": profile, **inputs}
        from . import capacity_v6_intent
        if profile == capacity_v6_intent.PROFILE:
            reservation=ledger.compute_config()["capacity_v6"]
            inputs={"policy":capacity_v6_intent.verify_reservation(reservation),**inputs}
    terms = {"action": action, "input": inputs}
    if fee_sponsor is not None:
        terms["fee_sponsor"] = fee_sponsor_reference(ledger, fee_sponsor)
    payload = ledger.transaction("compute", actor, terms)["payload"]
    return {"schema": HANDOFF, "chain_id": ledger.chain_id, "actor": actor, "payload": payload}


def read_proposal(ledger, selected_account, value):
    if _object(value, label="wallet proposal").get("schema") == ETHEREUM_CALL_HANDOFF:
        return read_ethereum_call(ledger, selected_account, value)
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


def read_ethereum_call(ledger, selected_account, handoff):
    """Translate an unsigned EVM suggestion at the wallet's certified native head."""
    from .wallet_ethereum_codec import address, quantity

    _object(handoff, {"schema", "chain_id", "code", "max_fee", "call"}, "Ethereum call handoff")
    if handoff["schema"] != ETHEREUM_CALL_HANDOFF or handoff["chain_id"] != ledger.chain_id:
        raise LedgerError("Ethereum call handoff belongs to a different native chain")
    from . import capacity_v6_intent
    if (ledger.compute_config() or {}).get("evm")==capacity_v6_intent.PROFILE:
        raise LedgerError("capacity v6 requires an explicit native resource-reservation proposal")
    actor = _identifier(selected_account, "selected wallet account")
    state = ledger._state
    owner = state["accounts"].get(actor)
    if not owner or "compute_id" not in owner:
        raise LedgerError("selected wallet account lacks an enrolled native EVM alias")
    call = _object(handoff["call"], label="Ethereum call")
    common = {"from", "to", "gas", "value"}
    if set(call) not in (common | {"data"}, common | {"input"}):
        raise LedgerError("provide from, to, gas, value and exactly one Ethereum input field")
    if address(call["from"]) != evm.native_address(owner["compute_id"]):
        raise LedgerError("Ethereum from address is not the selected native owner's alias")
    target = address(call["to"])
    contract = state["compute"].get("evm", {}).get(target)
    code = native.commitment(handoff["code"])
    if not contract or not contract["code"] or evm.code_commitment(contract["code"]) != code:
        raise LedgerError("Ethereum call target differs from the expected certified code")
    data = call.get("data", call.get("input"))
    if type(data) is not str or not data.startswith("0x") or len(data) > 2 + 2 * evm.MAX_INPUT:
        raise LedgerError("provide bounded 0x-prefixed Ethereum calldata")
    max_fee = _integer(quantity(handoff["max_fee"]), label="maximum native handoff fee")
    inputs = {"to": target, "code": code, "data": data[2:].lower(),
              "gas": quantity(call["gas"]), "value": quantity(call["value"])}
    payload = proposal(ledger, actor, "evm_call", inputs)["payload"]
    if payload["fee"] > max_fee:
        raise LedgerError("current native call fee exceeds the handoff budget")
    return payload


def record_proof(ledger, section, key):
    if section == "accounts":
        raise LedgerError("choose an application record section")
    from . import ordinary_job_archive
    if section == "jobs" and ordinary_job_archive.has_record(ledger._state["compute"], key):
        section = ordinary_job_archive.SECTION
    return state_proof.record_proof(ledger, section, key, PROOF)


def verify_record_proof(proof, trusted_root, section, key):
    if section == "accounts":
        raise LedgerError("choose an application record section")
    from . import ordinary_job_archive
    if section == "jobs" and type(proof) is dict and proof.get("section") == ordinary_job_archive.SECTION:
        record = state_proof.verify_record_proof(proof, native.commitment(trusted_root), ordinary_job_archive.SECTION, key, PROOF)
        ordinary_job_archive.validate_terminal(key, record)
        return record
    return state_proof.verify_record_proof(proof, native.commitment(trusted_root), section, key, PROOF)


def storage_proof(ledger, address, slot):
    """Return a slot witness tied to an application page in certified state."""
    evm.hex_bytes(address, 20, exact=20, label="EVM address")
    record = ledger._state.get("compute", {}).get("evm", {}).get(address)
    if record is None or not isinstance(record["storage"], evm_storage_tree.SlotTree):
        raise LedgerError("choose an authenticated-storage Prague account")
    return {"schema": STORAGE_PROOF, "account": record_proof(ledger, "evm", address),
            "nodes": record["storage"].proof(slot)}


def verify_storage_proof(proof, trusted_root, address, slot):
    _object(proof, {"schema", "account", "nodes"}, "Prague storage proof")
    if proof["schema"] != STORAGE_PROOF:
        raise LedgerError("unknown Prague storage proof")
    evm.hex_bytes(address, 20, exact=20, label="EVM address")
    record = verify_record_proof(proof["account"], trusted_root, "evm", address)
    metadata = _object(record["storage"], {"root", "count"}, "Prague storage commitment")
    try:
        return evm_storage_tree.verify_proof(metadata["root"], slot, proof["nodes"], count=metadata["count"])
    except ValueError as exc:
        raise LedgerError("invalid Prague slot witness") from exc


def inspect_application(ledger, section, key):
    if section == "jobs":
        from .native_jobs import job_identifier
        job_identifier(key)
    elif section == "wide_economy":
        from . import wide_economy
        wide_economy.record_key(key)
    elif not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}", key):
        raise LedgerError("enter a canonical application record ID")
    proof = record_proof(ledger, section, key)
    root = ledger.state_commitment()
    record = verify_record_proof(proof, root, section, key)
    if section == "contracts":
        record.pop("module")
    result = {"height": ledger.height, "tip": ledger.tip, "state_root": root, "record": record}
    if section == "wide_economy" and key.startswith("asset/"):
        # Reconciliation uses the complete verified state backing this record proof.
        result["accounting"] = wide_economy.reconcile(ledger)[record["id"]]
    return result
