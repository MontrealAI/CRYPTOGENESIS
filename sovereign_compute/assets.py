"""Wallet and SDK interface for the verified multi-asset reference contract."""

from functools import lru_cache
from pathlib import Path

from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer

from . import native, native_sdk


SOURCE = Path(__file__).with_name("contracts") / "multi_asset.wat"
CODE = (
    "a75be451391ea4502dd226725bad4ddacb4ce891e6bf3f6653ac094677338dcafe2b91e2991bfeaef25146e037ba775f:"
    "a3861747630ea174eb0d87e9b4ee388156b4c4bfae7a83c592a72c7d940187339e85c6024951828075a0b5d47b9793b9"
)
KINDS = {1: "lot", 2: "unique", 3: "credential"}
OPERATIONS = {"define": 1, "mint": 2, "transfer": 3, "revoke": 4}
# Covers the longest path in the reference module. Tests observe instruction and host costs.
FUEL = 500


@lru_cache(maxsize=1)
def module():
    from .runtime import compile_contract

    result = compile_contract(SOURCE.read_text(encoding="utf-8"))
    if digest("sovereign-compute-module-v1", result) != CODE:
        raise LedgerError("the reference compiler did not reproduce the pinned contract")
    return result


def _collection(state, identity):
    compute = state.get("compute")
    if compute is None:
        raise LedgerError("select a verified Compute network")
    key = str(_integer(identity, 1, native.storage_contract_limit(compute), "collection contract"))
    contract = compute["contracts"].get(key)
    if contract is None or contract["code"] != CODE:
        raise LedgerError("this collection does not use the approved multi-asset contract")
    return key, contract


def _account(state, name):
    account = state["accounts"].get(_identifier(name, "asset account"))
    if account is None or "compute_id" not in account:
        raise LedgerError("asset account is not registered on this network")
    return account["compute_id"]


def prepare(ledger, actor, action, contract, *, asset=None, other=None, amount=None):
    state = ledger.state
    _account(state, actor)
    if action == "deploy":
        if any(value is not None for value in (asset, other, amount)):
            raise LedgerError("collection installation accepts a contract identifier only")
        compute = state["compute"]
        _integer(contract, 1, native.storage_contract_limit(compute), "collection contract")
        return native_sdk.proposal(ledger, actor, "deploy", {"contract": contract, "module": module()})
    if action not in OPERATIONS:
        raise LedgerError("unknown asset operation")
    _, record = _collection(state, contract)
    _integer(asset, 1, 1024, "collection asset")
    if action == "define":
        target = _integer(other, 1, 3, "asset form")
    else:
        target = _account(state, other)
    quantity = _integer(amount, 1, label="asset quantity")
    call = {"operation": OPERATIONS[action], "args": [asset, target, quantity], "fuel": FUEL}
    fields = {"contract": contract, "code": record["code"], "epoch": record["epoch"], "value": 0,
              "dependencies": {}, "call": call}
    proposal = native_sdk.proposal(ledger, actor, "invoke", fields)
    body = ledger.transaction("compute", actor, proposal["payload"], valid_for=1)
    if native_sdk.simulate(ledger, body)["execution"]["status"] != "committed":
        raise LedgerError("the collection declined this operation at the verified head")
    return proposal


def inspect(ledger, contract, asset, account):
    state = ledger.state
    key, _ = _collection(state, contract)
    asset = _integer(asset, 1, 1024, "collection asset")
    who = _account(state, account)
    proof = native_sdk.record_proof(ledger, "contracts", key)
    root = ledger.state_commitment()
    record = native_sdk.verify_record_proof(proof, root, "contracts", key)
    words = record["words"]
    kind = KINDS.get(words.get(str(1024 + asset)))
    if kind is None:
        raise LedgerError("the asset has not been defined")
    return {"chain_id": ledger.chain_id, "height": ledger.height, "tip": ledger.tip, "state_root": root,
            "contract": contract, "asset": asset, "account": account, "kind": kind,
            "balance": str(words.get(str(4096 + 65536 * asset + who), 0)),
            "cap": str(words[str(asset)]), "live": str(words.get(str(2048 + asset), 0)),
            "issued": str(words.get(str(3072 + asset), 0))}
