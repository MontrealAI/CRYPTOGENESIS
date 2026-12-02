"""Certified fungible lots, unique items and bound credentials on native Compute."""

from base64 import b64encode
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from cryptogenesis import state_proof
from cryptogenesis.sdk import ACCOUNT_RECORD
from cryptogenesis.codec import digest
from cryptogenesis.crypto import _decode_base64
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object

from . import assets, native, native_sdk

SCHEMA = "sovereign.open-collection.v2"
SOURCE = Path(__file__).with_name("contracts") / "open_collection.wat"
TEMPLATE_SHA256 = "2f4134c58f8c975db69df4a2f066c17bddce3228e56a00ab4cc784ca21aca606"
SECTION_NAME = b"sovereign.collection.v2"
# One custom section, containing a 96-byte digest of the catalogue.
PREFIX = bytes([0, 1 + len(SECTION_NAME) + 96, len(SECTION_NAME)]) + SECTION_NAME
OPERATIONS = {**assets.OPERATIONS, "increase": 5, "decrease": 6, "clear": 7, "transfer-from": 8, "burn": 9}
FUEL = 800


def catalogue_commitment(document):
    _object(document, {"schema", "collection", "items"}, "collection catalogue")
    if document["schema"] != SCHEMA:
        raise LedgerError("unsupported catalogue version")
    _identifier(document["collection"], "collection identifier")
    items = _object(document["items"], label="catalogue items")
    if not 1 <= len(items) <= 1024:
        raise LedgerError("a catalogue needs between 1 and 1024 asset descriptions")
    for key, item in items.items():
        if (not isinstance(key, str) or not key.isascii() or not key.isdigit() or len(key) > 4
                or str(int(key)) != key or not 1 <= int(key) <= 1024):
            raise LedgerError("invalid catalogue asset identifier")
        _object(item, {"metadata", "rights"}, "asset documents")
        native.commitment(item["metadata"])
        native.commitment(item["rights"])
    return digest("open-collection-catalogue-v2", document)


@lru_cache(maxsize=1)
def _template():
    from wasmtime import wat2wasm

    template = bytes(wat2wasm(SOURCE.read_text(encoding="utf-8")))
    if sha256(template).hexdigest() != TEMPLATE_SHA256:
        raise LedgerError("the installed compiler did not reproduce the collection template")
    return template


def _module(document):
    commitment = bytes.fromhex(catalogue_commitment(document).replace(":", ""))
    return b64encode(_template() + PREFIX + commitment).decode("ascii")


def catalogue_descriptor(record):
    code = _decode_base64(record["module"], 24 * 1024)
    template = code[:-len(PREFIX)-96]
    if (record["epoch"] != 1 or sha256(template).hexdigest() != TEMPLATE_SHA256
            or code[-len(PREFIX)-96:-96] != PREFIX):
        return None
    return code[-96:-48].hex() + ":" + code[-48:].hex()


def catalogue_pin(record):
    value = catalogue_descriptor(record)
    if value is None:
        raise LedgerError("collection must use the original certified template and epoch")
    return value


def _record(ledger, contract):
    compute = ledger.state.get("compute")
    if compute is None:
        raise LedgerError("open collections require an active Compute profile")
    key = str(_integer(contract, 1, native.storage_contract_limit(compute), "collection contract"))
    record = compute["contracts"].get(key)
    if record is None:
        raise LedgerError("collection contract is absent")
    return record


def deploy(ledger, actor, contract, document):
    _integer(contract, 1, label="collection contract")
    return native_sdk.proposal(ledger, actor, "deploy", {"contract": contract, "module": _module(document)})


def prepare(ledger, actor, contract, asset, action, other, quantity, *, holder=None):
    record = _record(ledger, contract)
    catalogue_pin(record)
    if action not in OPERATIONS:
        raise LedgerError("unknown collection operation")
    state = ledger.state
    _integer(asset, 1, 1024, "collection asset")
    _integer(quantity, 0 if action == "clear" else 1, label="quantity")
    if action == "clear" and quantity != 0:
        raise LedgerError("clear allowance takes quantity zero")
    if action == "transfer-from":
        target = assets._account(state, holder) * 65536 + assets._account(state, other)
    else:
        if holder is not None:
            raise LedgerError("only delegated transfers specify a separate holder")
        target = _integer(other, 1, 3, "asset form") if action == "define" else assets._account(state, other)
    call = {"operation": OPERATIONS[action], "args": [asset, target, quantity], "fuel": FUEL}
    value = native_sdk.proposal(ledger, actor, "invoke", {"contract": contract, "code": record["code"],
        "epoch": 1, "value": 0, "call": call, "dependencies": {}})
    body = ledger.transaction("compute", actor, value["payload"], valid_for=1)
    if native_sdk.simulate(ledger, body)["execution"]["status"] != "committed":
        raise LedgerError("collection declined the proposed action at this certified head")
    return value


def inspect(ledger, contract, asset, holder, *, delegate=None, document=None):
    asset = _integer(asset, 1, 1024, "collection asset")
    _record(ledger, contract)
    proof = native_sdk.record_proof(ledger, "contracts", str(contract))
    root = ledger.state_commitment()
    account_proofs = {name: state_proof.record_proof(ledger, "accounts", name, ACCOUNT_RECORD)
                      for name in dict.fromkeys(n for n in (holder, delegate) if n is not None)}
    values = verify_position(root, contract, asset, holder, proof, account_proofs, delegate=delegate, document=document)
    return {"chain_id": ledger.chain_id, "height": ledger.height, "tip": ledger.tip, "root": root,
            "proof": proof, "account_proofs": account_proofs, **values}


def verify_position(root, contract, asset, holder, proof, account_proofs, *, delegate=None, document=None):
    """Reconstruct the balance and allowances using an independently obtained state root."""
    _integer(asset, 1, 1024, "collection asset")
    _integer(contract, 1, label="collection contract")
    _identifier(holder, "holder")
    names = {holder} if delegate is None else {holder, _identifier(delegate, "delegate")}
    _object(account_proofs, names, "named account proofs")
    accounts = {name: state_proof.verify_record_proof(account_proofs[name], root, "accounts", name, ACCOUNT_RECORD)["compute_id"] for name in names}
    owner = accounts[holder]
    record = native_sdk.verify_record_proof(proof, root, "contracts", str(contract))
    commitment = catalogue_pin(record)
    words = record["words"]

    def word(slot):
        return words.get(str(slot), 0)
    kind = assets.KINDS.get(word(1024 + asset))
    if kind is None:
        raise LedgerError("asset has not been defined")
    balance = word(4096 + 65536 * asset + owner)
    result = {"contract": contract, "asset": asset, "kind": kind, "catalogue": commitment,
        "balance": str(balance), "cap": str(word(asset)), "issued": str(word(3072 + asset)),
        "live": str(word(2048 + asset)), "holder": holder}
    if document is not None:
        if catalogue_commitment(document) != commitment or str(asset) not in document["items"]:
            raise LedgerError("catalogue does not authenticate this asset description")
        result["documents"] = document["items"][str(asset)]
    if delegate is not None:
        spender = accounts[delegate]
        # For unique items the delegate is cleared on every transfer or retirement.
        amount = 0
        if kind == "unique":
            amount = int(balance == 1 and word(134217728 + asset) == spender)
        elif kind == "lot":
            amount = word(2**40 + (asset << 32) + (owner << 16) + spender)
        result.update(delegate=delegate, allowance=str(amount))
    return result


def signing_review(ledger, payload):
    """Name the parties and identify collection units in a wallet signing review."""
    details = payload["input"]
    action = payload["action"]
    if action == "deploy":
        record = {"module": details["module"], "epoch": 1}
    elif action in ("invoke", "agent_invoke"):
        record = ledger.state["compute"]["contracts"].get(str(details["contract"]))
        if record is None:
            return {}
    else:
        return {}
    try:
        commitment = catalogue_pin(record)
    except (ValueError, TypeError):
        return {}
    result = {"collection_catalogue": commitment, "asset_contract": str(details["contract"])}
    if action == "deploy":
        return {**result, "asset_action": "asset_deploy"}
    operation = next((label for label, code in OPERATIONS.items() if code == details["call"]["operation"]), None)
    if operation is None:
        return {}
    asset, target, quantity = details["call"]["args"]
    result.update(asset_action="asset_" + operation, asset_identity=str(asset), asset_quantity=str(quantity))
    if operation == "define":
        return {**result, "asset_kind": assets.KINDS.get(target)}
    names = {info["compute_id"]: name for name, info in ledger.state["accounts"].items()}
    if operation == "transfer-from":
        holder, target = divmod(target, 65536)
        result["asset_holder"] = names.get(holder)
    if operation in ("increase", "decrease", "clear"):
        result["asset_delegate"] = names.get(target)
    else:
        result["asset_recipient"] = names.get(target)
    return result
