"""Dispatch checkpoint reads to the authenticated Prague profile."""

from . import evm, prague, prague_resources


PROFILES = (evm.PROFILE, prague.PROFILE, prague_resources.PROFILE)


def query(ledger, actor, address, code, data, *, gas=100_000):
    if (ledger.compute_config() or {}).get("evm") == prague_resources.PROFILE:
        from . import prague_resource_execution

        return prague_resource_execution.query(ledger, actor, address, code, data, gas=gas)
    return prague.query(ledger, actor, address, code, data, gas=gas)
