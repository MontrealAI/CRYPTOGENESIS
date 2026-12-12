"""Plan a local TEST Job stage from already approved Compute v2 intents.

The caller supplies one or two independent signed actions. There is no queue
or signing authority here. A single pending item can close immediately.
"""
from cryptogenesis.ledger import LedgerError
from . import native

STAGES = ("job_commission", "job_submit", "job_review", "job_accept", "job_settle")


def prepare_stage(chain, intents):
    """Return the actual validated native block proposal in caller order."""
    if (chain.compute_config() or {}).get("profile") != native.BATCH_PROFILE:
        raise LedgerError("requires native valueless Compute v2")
    if type(intents) is not list or not 1 <= len(intents) <= 2:
        raise LedgerError("submit one or two signed Job actions")
    chain.validate_native_batch(intents)
    stage, identifiers = None, set()
    for item in intents:
        try:
            kind = item["body"]["kind"]
            payload = item["body"]["payload"]
            action, name = payload["action"], payload["input"]["job"]
        except (KeyError, TypeError) as error:
            raise LedgerError("missing Job action") from error
        if (kind != "compute" or action not in STAGES or stage not in (None, action)
                or type(name) is not str or name in identifiers):
            raise LedgerError("use distinct Jobs at the same stage")
        stage = action
        identifiers.add(name)
    # The native ledger verifies both signature families, authority, nonces,
    # stage conditions, signed consent to batching and resource limits.
    return chain.prepare_block(intents)
