"""Signed certified-time Prague requests under the existing resource bounds."""

from cryptogenesis.ledger import LedgerError, _object

from . import prague_resources


PROFILE = "eels-prague-certified-time-v4"
MAX_CREATE_GAS = prague_resources.MAX_CREATE_GAS
MAX_CALL_GAS = prague_resources.MAX_CALL_GAS


def active(state):
    from cryptogenesis.evolution_registry import active as descriptor

    value = descriptor(state, "evm")
    if not value or value["implementation"] != PROFILE:
        return False
    from . import prague, prague_temporal_execution

    return (value["specification"] == prague_temporal_execution.specification()
            and value["dependencies"] == prague.dependencies())


def prepare(action, data):
    _object(data, label="native EVM action")
    if data.get("runtime") != PROFILE:
        raise LedgerError("sign the exact active certified-time Prague profile")
    return prague_resources.prepare(action, {**data, "runtime": prague_resources.PROFILE})


def signing_review(payload, message):
    return {**prague_resources.signing_review(payload, message), "evm_runtime": PROFILE}
