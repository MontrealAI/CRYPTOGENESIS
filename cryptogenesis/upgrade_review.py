"""Predecessor-selected admission of upgrades, restricted to opted-in native TEST.

Both implementations require the existing governor quorum and component reviewer.
V2 binds both signatures to the exact intended governor identities in addition
to the transition and outgoing checkpoint. Only installed rules may execute.
"""
from .codec import digest
from .ledger import LedgerError, _identifier, _object

COMPONENT = "governance-implementation"
ORIGINAL = "domain-review-v1"
BOUND = "approval-set-review-v2"
BINDING = "reviewed_governors"


def specification(version):
    if version not in (ORIGINAL, BOUND):
        raise LedgerError("unknown governance implementation")
    return digest("native-upgrade-review-v1", {
        "implementation": version,
        "authority": "predecessor-governor-quorum-and-domain-reviewer",
        "review": "intent" if version == ORIGINAL else "intent-and-exact-sorted-governor-set",
        "activation": "after-certified-predecessor", "constitutional-amendment": False,
    })


def validate(descriptor, version):
    if (descriptor["implementation"] != version or descriptor["specification"] != specification(version)
            or "reservation" in descriptor or "interpreter" in descriptor):
        raise LedgerError("unrecognized installed governance rule or downgrade")


def validate_review(active, payload, members=None):
    selected = active.get(COMPONENT)
    if selected is None or selected["implementation"] == ORIGINAL:
        if BINDING in payload:
            raise LedgerError("approval-set review is not active")
        return
    validate(selected, BOUND)
    names = payload.get(BINDING)
    if type(names) is not list or not 3 <= len(names) <= 7:
        raise LedgerError("approval-set review requires named governors")
    for name in names:
        _identifier(name, "reviewed governor")
    if names != sorted(set(names)):
        raise LedgerError("reviewed governors must be unique and ordered")
    if members is not None and (len(names) < 2 * len(members) // 3 + 1 or set(names) - members.keys()):
        raise LedgerError("reviewed governors must form a current quorum")


def bind(ledger, payload, governors):
    """Build a V2 payload before detached governor and component review."""
    state = ledger.state
    data = dict(_object(payload, label="capability payload"))
    if BINDING in data:
        raise LedgerError("cannot overwrite an existing review commitment")
    data[BINDING] = sorted(governors)
    validate_review(state["evolution_registry"]["active"], data, state["governors"])
    return data


def check_signers(state, payload, approvals):
    # Called after governor signature verification, before applying any new rule.
    validate_review(state["evolution_registry"]["active"], payload, state.get("governors"))
    if BINDING in payload and payload[BINDING] != sorted(approvals):
        raise LedgerError("actual approvals differ from the reviewed governor set")
