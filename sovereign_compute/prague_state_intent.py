"""Signed input contract for authenticated slot execution."""

from cryptogenesis.ledger import LedgerError, _object

from . import prague_resources

PROFILE = "eels-prague-authenticated-storage-v5"
MAX_SLOT_READS = 512
MAX_SLOT_WRITES = 256


def active(state):
    from cryptogenesis.evolution_registry import active as descriptor
    from . import prague, prague_state_execution

    value = descriptor(state, "evm")
    return (value is not None and value["implementation"] == PROFILE
            and value["specification"] == prague_state_execution.specification()
            and value["dependencies"] == prague.dependencies())


def prepare(action, data):
    _object(data, label="native EVM action")
    if data.get("runtime") != PROFILE:
        raise LedgerError("sign the exact active authenticated-storage Prague profile")
    return prague_resources.prepare(action, {**data, "runtime": prague_resources.PROFILE})


def signing_review(payload, message):
    return {**prague_resources.signing_review(payload, message), "evm_runtime": PROFILE,
            "evm_fee_settlement": "verified-message-gas-up-to-reservation"}
