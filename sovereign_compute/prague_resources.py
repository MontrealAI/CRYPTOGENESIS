"""Deterministic signed-input bounds for the opt-in Prague resource profile."""

from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError, _integer, _object

from . import evm


PROFILE = "eels-prague-resource-message-v3"
MAX_CREATE_GAS = 8_000_000
MAX_CALL_GAS = evm.MAX_GAS
ACTIONS = frozenset({"evm_create", "evm_call"})


def active(state):
    from cryptogenesis.evolution_registry import active as descriptor

    value = descriptor(state, "evm")
    if not value or value["implementation"] != PROFILE:
        return False
    from . import prague, prague_resource_execution

    return (value["specification"] == prague_resource_execution.specification()
            and value["dependencies"] == prague.dependencies())


def prepare(action, data):
    """Check the signed runtime and message fields, then return worker input."""
    if action not in ACTIONS:
        raise LedgerError("the Prague resource profile requires a separate creation or call")
    _object(data, label="native EVM action")
    if data.get("runtime") != PROFILE:
        raise LedgerError("sign the exact active Prague runtime profile")
    message = {key: value for key, value in data.items() if key != "runtime"}
    if action == "evm_call":
        return evm.intent(action, message)
    _object(message, {"data", "gas", "value"}, "native EVM creation")
    if not evm.hex_bytes(message["data"], evm.MAX_INPUT, label="EVM initcode"):
        raise LedgerError("native EVM creation requires initcode")
    _integer(message["gas"], 1, MAX_CREATE_GAS, "Prague creation gas")
    _integer(message["value"], label="EVM native value")
    return message


def signing_review(payload, message):
    """Describe the exact authenticated message without changing fee or value units."""
    if payload["action"] == "evm_call":
        return {**evm.signing_review({**payload, "input": message}), "evm_runtime": PROFILE}
    value = message["value"]
    debit = value + (0 if "fee_sponsor" in payload else payload["fee"])
    return {"evm_action": "evm_create", "evm_selector": None, "evm_address": None, "evm_code": None,
            "evm_runtime": PROFILE, "evm_gas": str(message["gas"]), "evm_value": str(value),
            "evm_bytes": str(len(message["data"]) // 2),
            "evm_input": digest("sovereign-prague-call-data-v1", message["data"]),
            "evm_native_debit": str(debit)}
