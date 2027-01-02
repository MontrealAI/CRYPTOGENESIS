"""Wallet ABI decoding for explicitly enrolled, byte-identical Solidity contracts."""

from functools import lru_cache
from importlib.resources import files
import json

from . import evm, forks, prague, prague_resources, prague_state_intent, prague_temporal_intent


@lru_cache(maxsize=1)
def _enrolled():
    compiled = json.loads(files("qualification").joinpath("prague", "contracts.json").read_text())["artifacts"]
    return {evm.code_commitment(entry["runtime"]): (name, entry) for name, entry in compiled.items()}


def signing_review(ledger, payload):
    if payload.get("action") not in evm.ACTIONS:
        return {}
    profile = (ledger.compute_config() or {}).get("evm")
    from . import capacity_v6_intent
    if profile == capacity_v6_intent.PROFILE:
        reservation=ledger.compute_config()["capacity_v6"]
        capacity_v6_intent.prepare(payload["action"],payload["input"],reservation)
        return capacity_v6_intent.review(payload,reservation)
    if profile == prague_state_intent.PROFILE:
        data = prague_state_intent.prepare(payload["action"], payload["input"])
        fields = prague_state_intent.signing_review(payload, data)
    elif profile == prague_temporal_intent.PROFILE:
        data = prague_temporal_intent.prepare(payload["action"], payload["input"])
        fields = prague_temporal_intent.signing_review(payload, data)
    elif profile == prague_resources.PROFILE:
        data = prague_resources.prepare(payload["action"], payload["input"])
        fields = prague_resources.signing_review(payload, data)
    else:
        data = (forks if profile in forks.PROFILES else prague).inputs(profile, payload["input"])
        fields = evm.signing_review({**payload, "input": data})
    if profile in (prague.PROFILE, *forks.PROFILES):
        fields["evm_runtime"] = profile
    if not fields or payload["action"] == "evm_create":
        return fields
    if payload["action"] == "evm_wasm_atomic":
        from . import omega_assets
        leg = data["wasm"]
        if leg["call"]["operation"] in omega_assets.OPS.values():
            fields.update(omega_assets.review(ledger, {"action": "invoke", "input": leg}))
    message = evm.intent(payload["action"], data)
    selected = _enrolled().get(message["code"])
    if not selected:
        return fields
    name, module = selected
    for function in module["abi"]:
        if function["type"] != "function":
            continue
        args = function["inputs"]
        signature = function["name"] + "(" + ",".join(arg["type"] for arg in args) + ")"
        if module["selectors"][signature] != message["data"][:8]:
            continue
        if len(message["data"]) != 8 + 64 * len(args) or any(arg["type"] not in ("address", "uint256", "bool") for arg in args):
            return fields
        owners = {evm.native_address(account["compute_id"]): who for who, account in ledger.state["accounts"].items()}
        decoded = []
        for index, arg in enumerate(args):
            word = message["data"][8 + 64 * index:8 + 64 * (index + 1)]
            if arg["type"] == "address":
                if word[:24] != "0" * 24:
                    return fields
                address = word[24:]
                value = "0x" + address + (f" ({owners[address]})" if address in owners else "")
            elif arg["type"] == "bool":
                if int(word, 16) > 1:
                    return fields
                value = "true" if int(word, 16) else "false"
            else:
                value = str(int(word, 16))
            decoded.append(f'{arg["name"]} = {value}')
        if name == "NativeEscrow" and signature == "withdraw(address,uint256)":
            fields["evm_escrow_debit"] = str(int(message["data"][-64:], 16))
        fields.update(evm_method=f"{name}.{signature}", evm_arguments="\n".join(decoded))
        return fields
    return fields
