"""Frozen review boundary for successor regimes. This module cannot authorize activation."""

from .codec import digest
from .ledger import LedgerError

ORDINARY = (
    "agent-interfaces", "application-standards", "consensus", "cryptography", "economics-implementation",
    "execution", "governance-implementation", "networking", "storage", "verification",
)
PROTECTED = (
    "asset-identities", "authorization", "canonical-chain", "economic-obligations", "escrow",
    "evidence", "finality", "governing-authority", "integrity", "legitimate-ownership",
    "native-supply", "operating-and-licensing-rights",
)
SCHEMA = "sovereign.evolution-constitution.v1"
# The source-level regression also checks that the committed review function still matches these bytes.
CLASSIFIER_SHA256 = "add86ff89d3aecdab1a219c8679cb2d018a7c8ad6b52018cc11f5617e100a647"


def pin():
    rules = {
        "schema": SCHEMA, "review_logic_sha256": CLASSIFIER_SHA256, "ordinary": list(ORDINARY),
        "protected": list(PROTECTED), "financial_supply": "fixed-genesis-allocation",
        "ordinary_authority": "existing-enrolled-roles-exact-independent-approval",
        "constitutional_amendment": "held-until-distinct-participant-procedure-is-approved",
        "emergency": "stop-local-admission-only", "canonical_history": "single-authenticated-lineage",
        "custody": "owner-authorization-and-recovery-continuity",
        "research": "proposal-only", "compatibility": "exact-resume-or-continue-original-regime",
    }
    return digest("sovereign-evolution-constitution-v1", rules)


def review(current_pin, proposed_pin, *, changes, action):
    """Classify registry-derived changes under the locally installed predecessor constitution."""
    if current_pin != pin() or proposed_pin != current_pin:
        raise LedgerError("constitutional change held pending separately approved participant safeguards")
    if action == "constitutional":
        raise LedgerError("no constitutional amendment procedure or thresholds have been admitted")
    if (type(changes) not in (list, tuple) or not changes or len(changes) > len(ORDINARY)
            or any(type(item) is not str for item in changes) or len(set(changes)) != len(changes)):
        raise LedgerError("supply distinct change domains derived from committed regime descriptors")
    if action == "ordinary":
        if any(domain not in ORDINARY for domain in changes):
            raise LedgerError("unknown or protected change cannot use ordinary upgrade review")
        outcome = "eligible-for-independent-review"
    elif action == "emergency-stop" and tuple(changes) == ("local-admission",):
        outcome = "local-operator-may-stop-intake"
    else:
        raise LedgerError("action outside the governing authority of this constitution")
    return {"schema": SCHEMA, "constitution": current_pin, "action": action,
            "changes": sorted(changes), "outcome": outcome, "activation_authority": False}
