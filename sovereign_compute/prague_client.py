"""Dispatch checkpoint reads to the authenticated Prague profile."""

from . import evm, prague, prague_resources, prague_temporal_intent


PROFILES = (evm.PROFILE, prague.PROFILE, prague_resources.PROFILE, prague_temporal_intent.PROFILE)


def query(ledger, actor, address, code, data, *, gas=100_000):
    profile = (ledger.compute_config() or {}).get("evm")
    if profile == prague_temporal_intent.PROFILE:
        from . import prague_temporal_execution

        return prague_temporal_execution.query(ledger, actor, address, code, data, gas=gas)
    if profile == prague_resources.PROFILE:
        from . import prague_resource_execution

        return prague_resource_execution.query(ledger, actor, address, code, data, gas=gas)
    return prague.query(ledger, actor, address, code, data, gas=gas)
