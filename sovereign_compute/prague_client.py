"""Dispatch checkpoint reads to the authenticated Prague profile."""

from . import evm, forks, prague, prague_resources, prague_state_intent, prague_temporal_intent


from . import capacity_v6_intent
PROFILES = (evm.PROFILE, *forks.PROFILES, prague.PROFILE, prague_resources.PROFILE, prague_temporal_intent.PROFILE,
            prague_state_intent.PROFILE, capacity_v6_intent.PROFILE)


def query(ledger, actor, address, code, data, *, gas=100_000):
    profile = (ledger.compute_config() or {}).get("evm")
    if profile == capacity_v6_intent.PROFILE:
        from . import capacity_v6_execution
        return capacity_v6_execution.query(ledger,actor,address,code,data,gas=gas)
    if profile in forks.PROFILES:
        return forks.query(ledger, actor, address, code, data, gas=gas)
    if profile == prague_state_intent.PROFILE:
        from . import prague_state_execution

        return prague_state_execution.query(ledger, actor, address, code, data, gas=gas)
    if profile == prague_temporal_intent.PROFILE:
        from . import prague_temporal_execution

        return prague_temporal_execution.query(ledger, actor, address, code, data, gas=gas)
    if profile == prague_resources.PROFILE:
        from . import prague_resource_execution

        return prague_resource_execution.query(ledger, actor, address, code, data, gas=gas)
    return prague.query(ledger, actor, address, code, data, gas=gas)
