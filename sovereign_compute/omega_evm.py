"""Unsigned native handoffs combining a sealed operating right with reviewed EVM escrow."""

from functools import lru_cache
from importlib.resources import files
import json

from cryptogenesis.ledger import LedgerError, _integer
from . import evm, native_sdk, omega_assets, prague_client


@lru_cache(maxsize=1)
def _escrow():
    module = json.loads(files("qualification").joinpath("prague", "contracts.json").read_text())["artifacts"]["NativeEscrow"]
    return evm.code_commitment(module["runtime"]), module["selectors"]


def position(ledger, account, contract, description, escrow):
    """Read the same certified head's native rights, Solidity custody and depositor claim."""
    asset = omega_assets.inspect(ledger, contract, description, account=account)
    code, selectors = _escrow()
    principal = evm.native_address(asset["principal"]["id"])
    record = native_sdk.verify_record_proof(native_sdk.record_proof(ledger, "evm", escrow),
                                            ledger.state_commitment(), "evm", escrow)
    if evm.code_commitment(record["code"]) != code:
        raise LedgerError("use the enrolled escrow implementation at its certified address")
    result = prague_client.query(ledger, account, escrow, code, selectors["deposits(address)"] + principal.rjust(64, "0"))
    if result["outcome"] != "success" or len(result["output"]) != 64:
        raise LedgerError("the certified escrow failed to return the depositor claim")
    return {"chain_id": ledger.chain_id, "height": ledger.height, "root": ledger.state_commitment(),
            "asset": asset["id"], "description": asset["commitment"], "owner_id": str(asset["owner_id"]),
            "qualification": asset["qualification"], "principal": asset["principal"], "escrow": escrow,
            "escrow_code": code, "native_balance": str(record["balance"]),
            "depositor": principal, "deposited_native": str(int(result["output"], 16))}


def prepare_operation(ledger, account, contract, description, escrow, amount, capability=1, *, gas=130_000):
    """Prepare a voluntary payment to the reviewed owner on one successful licensed operation."""
    view = position(ledger, account, contract, description, escrow)
    _integer(amount, 1, int(view["deposited_native"]), "native escrow charge")
    if view["qualification"] != "exact-settled-job" or not view["principal"]["can_operate"]:
        raise LedgerError("the qualified asset must authorize this operator")
    if not 1 <= _integer(capability, 1) <= len(description["capabilities"]):
        raise LedgerError("the requested capability is absent from the sealed description")
    wasm = omega_assets.prepare(ledger, account, "operate", contract, {"capability": capability})["proposal"]["payload"]["input"]
    payee = evm.native_address(int(view["owner_id"]))
    code, selectors = _escrow()
    calldata = selectors["withdraw(address,uint256)"] + payee.rjust(64, "0") + f"{amount:064x}"
    message = {"to": escrow, "code": code, "data": calldata, "value": 0, "gas": gas}
    proposal = native_sdk.proposal(ledger, account, "evm_wasm_atomic", {"first": "evm", "evm": message, "wasm": wasm})
    return {"authority": "unsigned-only", "review": view, "payee": payee, "native_charge": str(amount), "proposal": proposal}
