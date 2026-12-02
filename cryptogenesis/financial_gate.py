"""Verify separately authorized launch or restart authority for a financial genesis."""

from dataclasses import dataclass
from hmac import compare_digest
import re

from .codec import canonical, digest
from .ledger import LedgerError, _identifier, _integer, _object


POLICY = "cryptogenesis.financial-authority.v1"
APPROVAL = "cryptogenesis.financial-activation.v1"
DOMAIN = b"CRYPTOGENESIS/owner-approved-activation/v1\x00"
_SHA = re.compile(r"[0-9a-f]{40}")
_DIGEST = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


@dataclass(frozen=True)
class ReviewedCompute:
    chain_id: str
    release_sha: str
    topology_sha256: str
    evidence_id: str
    reviewer_keys: frozenset


@dataclass(frozen=True)
class ReviewedCommerce:
    chain_id: str
    release_sha: str
    topology_sha256: str
    core_evidence_id: str
    evidence_id: str
    reviewer_keys: frozenset


@dataclass(frozen=True)
class AuthorizedActivation:
    chain_id: str
    release_sha: str
    topology_sha256: str
    approval_id: str
    compute_review: str | None = None
    commerce_review: str | None = None


def policy_pin(policy):
    return digest("financial-activation-authority", policy)


def message(statement):
    return DOMAIN + canonical(statement)


def verify(ledger, policy, approval, *, release_sha, topology_sha256, at_unix, other_keys=(), compute_review=None,
           commerce_review=None):
    pinned = ledger.genesis.get("financial_authority")
    _object(policy, {"schema", "authorities"}, "financial activation policy")
    if pinned is None or policy["schema"] != POLICY or not compare_digest(policy_pin(policy), pinned):
        raise LedgerError("financial activation policy differs from the genesis pin")
    authorities = _object(policy["authorities"], label="financial activation authorities")
    if len(authorities) not in (4, 7):
        raise LedgerError("financial activation uses four or seven distinct review authorities")
    state = ledger.state
    all_keys = set(other_keys)
    for name, entry in authorities.items():
        _identifier(name, "financial authority")
        if name in set(state["accounts"]) | set(state["validators"]) | set(state.get("governors", ())):
            raise LedgerError("activation authority needs its own role identity")
        ledger._policy(entry, state["retired_families"], admitted=ledger.active_algorithms)
        ledger._ensure_distinct_keys(state, entry)
        proposed = set(entry["keys"].values())
        if proposed & all_keys:
            raise LedgerError("activation authorities must have disjoint signing keys")
        all_keys.update(proposed)
    _object(approval, {"statement", "approvals"}, "activation approval")
    statement = _object(approval["statement"], {"schema", "chain_id", "release", "topology_sha256",
                                                "review_evidence", "issued_at", "valid_until"}, "activation statement")
    if (type(release_sha) is not str or not _SHA.fullmatch(release_sha)
            or type(topology_sha256) is not str or not re.fullmatch("[0-9a-f]{64}", topology_sha256)
            or statement["schema"] != APPROVAL or statement["chain_id"] != ledger.chain_id
            or statement["release"] != release_sha or statement["topology_sha256"] != topology_sha256):
        raise LedgerError("activation does not cover the exact chain, source and operator topology")
    expected = {"security", "operators", "hardware", "recovery", "economics"}
    commerce = "commerce_admission" in ledger.genesis
    if commerce:
        expected.add("commerce")
    evidence = _object(statement["review_evidence"], expected, "review evidence commitments")
    if any(type(value) is not str or not _DIGEST.fullmatch(value) for value in evidence.values()):
        raise LedgerError("activation requires all exact external qualification commitments")
    if "compute_admission" in ledger.genesis:
        if (not isinstance(compute_review, ReviewedCompute)
                or (compute_review.chain_id, compute_review.release_sha, compute_review.topology_sha256)
                    != (ledger.chain_id, release_sha, topology_sha256)
                or evidence["security"] != compute_review.evidence_id
                or set(compute_review.reviewer_keys) & all_keys):
            raise LedgerError("financial Compute needs separate exact authorities and owner approval of its reviewed evidence")
    elif compute_review is not None:
        raise LedgerError("unexpected Compute review for a foundation-only activation")
    if commerce:
        if (not isinstance(commerce_review, ReviewedCommerce)
                or (commerce_review.chain_id, commerce_review.release_sha, commerce_review.topology_sha256,
                    commerce_review.core_evidence_id) != (ledger.chain_id, release_sha, topology_sha256, compute_review.evidence_id)
                or evidence["commerce"] != commerce_review.evidence_id
                or set(commerce_review.reviewer_keys) & (all_keys | set(compute_review.reviewer_keys))):
            raise LedgerError("financial commerce needs disjoint application reviewers and explicit owner approval")
    elif commerce_review is not None:
        raise LedgerError("unexpected commerce review for this activation profile")
    issued = _integer(statement["issued_at"], label="authorization issuance")
    expires = _integer(statement["valid_until"], issued + 1, label="authorization expiration")
    now = _integer(at_unix, label="activation verification time")
    if not issued <= now < expires:
        raise LedgerError("the financial activation authorization is unavailable or expired")
    checked = _object(approval["approvals"], label="activation signature bundles")
    if not set(checked) <= set(authorities) or len(checked) < 2 * len(authorities) // 3 + 1:
        raise LedgerError("activation needs a quorum of separately enrolled authorities")
    for name, signatures in checked.items():
        ledger._authorize(authorities[name], signatures, message(statement), state["retired_families"],
                          exclude_retired=True)
    return AuthorizedActivation(ledger.chain_id, release_sha, topology_sha256, digest("financial-activation", statement),
                                compute_review.evidence_id if compute_review else None,
                                commerce_review.evidence_id if commerce_review else None)
