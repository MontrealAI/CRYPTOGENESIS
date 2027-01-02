"""Read-only proposal check for an already signed TEST Compute envelope.

Use a locally verified, stationary ledger. This function cannot submit, sign,
vote or commit. A valid proposal establishes no finality or execution outcome.
"""
from hashlib import sha256

from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import LedgerError
from sovereign_compute import native_sdk


def _head(chain):
    return (chain.chain_id, chain.height, chain.tip, chain.state_commitment())


def inspect_compute(chain, item):
    """Check the exact envelope on fresh copies. Any exception means no result."""
    head = _head(chain)
    source = chain.fork(reuse_proposal=False)
    genesis = source.genesis
    if (_head(source) != head or "financial_authority" in genesis
            or genesis.get("native_asset", {}).get("symbol") != "TEST"):
        raise ValueError("requires stable TEST head")
    raw = canonical(item)
    submitted = loads(raw)
    if (type(submitted) is not dict or type(submitted.get("body")) is not dict
            or submitted["body"].get("kind") != "compute"
            or submitted["body"].get("chain_id") != source.chain_id
            or type(submitted.get("signatures")) is not dict or not submitted["signatures"]):
        raise ValueError("requires a signed Compute envelope for this chain")

    # Simulation does not check the owner's signature or the full block rules.
    # Never infer proposal validity, authority or settlement from its result.
    try:
        simulated = native_sdk.simulate(source.fork(reuse_proposal=False), submitted["body"])
        predicted = simulated["execution"]
        forecast = {"status": predicted["status"], "evm": predicted.get("evm", {}).get("outcome")}
    except LedgerError:
        forecast = None
    if canonical(submitted) != raw:
        raise ValueError("simulation changed envelope")

    try:
        body = source.fork(reuse_proposal=False).prepare_block([submitted])
    except LedgerError:
        admission = "REFUSED"
        proposed_root = None
    else:
        # Force re-execution without the proposer's cached candidate.
        validated = source.fork(reuse_proposal=False).validate_proposal(body)
        if (validated["height"] != head[1] + 1 or validated["state_root"] != body["state_root"]
                or canonical(body["transactions"]) != canonical([loads(raw)])):
            raise ValueError("proposal differs on re-execution")
        proposed_root = validated["state_root"]
        admission = "PROPOSAL_VALID"
    if _head(chain) != head or _head(source) != head or canonical(item) != raw:
        raise ValueError("head or signed intent changed")
    return {
        "chain_id": head[0], "height": head[1], "tip": head[2], "state_root": head[3],
        "signed_envelope_sha256": sha256(raw).hexdigest(),
        "sdk_simulation": forecast, "native_admission": admission, "proposed_root": proposed_root,
        "finality": "UNKNOWN", "retry": False, "permissions": [],
    }
