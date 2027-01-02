"""Measured capacity selection for a prospective governed research profile.

The authenticated governance adapter MUST verify both evidence provenance and the
frontier record's native commitment before invoking these pure functions. A
measurement is not a policy merely because an operator supplies it. No existing
runtime/Genesis is changed by this module.
"""
from sovereign_capacity_policy import (
    DIMS, EIP7825, OSAKA, commitment, fields, fits, require, vector, verify_policy,
)

SCHEMA = "sovereign-capacity-frontier-v1"


def measured_frontier(evidence, record, trusted_frontier_commitment):
    """Choose the largest componentwise qualified single-message reservation.

    Block overhead is measured and committed separately because even one
    transaction needs quorum signatures and protocol framing. This is a
    rectangular inner envelope only: the evidence must qualify simultaneous
    extrema, not merely independent per-dimension measurements. The block
    aggregate is still enforced separately. No universal native gas constant.
    """
    fields(record, ("schema", "evidence", "minimum_block_overhead", "joint_envelope_qualified"))
    require(record["schema"] == SCHEMA and record["evidence"] == commitment(evidence),
            "frontier/evidence binding differs")
    require(commitment(record) == trusted_frontier_commitment,
            "unadmitted frontier record")
    require(record["joint_envelope_qualified"] is True, "dimension maxima not jointly qualified")
    qualified_tx = vector(evidence["tx_qualified"])
    block = vector(evidence["block_qualified"])
    overhead = vector(record["minimum_block_overhead"])
    require(fits(overhead, block), "measured overhead exceeds block capacity")
    selected = {k: min(qualified_tx[k], block[k] - overhead[k]) for k in DIMS}
    if evidence["mode"] == OSAKA:
        selected["gas"] = min(selected["gas"], EIP7825)
    require(selected["gas"] > 0 and selected["wire_bytes"] > 0,
            "no qualified transaction after measured overhead")
    return selected, block


def select_policy(policy, evidence, record, trusted_frontier_commitment):
    """Construct the maximum policy; do not accept an unexplained lower ceiling."""
    tx, block = measured_frontier(evidence, record, trusted_frontier_commitment)
    selected = {**policy, "tx": tx, "block": block}
    verify_policy(selected, evidence)
    return selected


def verify_maximum(policy, evidence, record, trusted_frontier_commitment):
    """Verify exact selected values, rejecting arbitrary in-profile underfill."""
    tx, block = measured_frontier(evidence, record, trusted_frontier_commitment)
    require(policy["tx"] == tx and policy["block"] == block,
            "policy differs from approved maximum qualified frontier")
    return verify_policy(policy, evidence)
