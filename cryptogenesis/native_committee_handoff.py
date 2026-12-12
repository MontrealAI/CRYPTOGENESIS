"""Certify bounded committees selected from an explicitly enrolled registry."""

from copy import deepcopy
import re

from . import dynamic_roster_policy, founder_authority
from . import validator_registry_governance as managed_registry
from .codec import canonical, digest
from .ledger import (
    LedgerError, PQ_ONLY_ALGORITHMS, SOV_DYNAMIC_ROSTER_LIMIT, SOV_DYNAMIC_ROSTER_OPERATION,
    VALIDATORS, _identifier, _integer, _object,
)


FIELD = "validator_committee_handoff"
REVIEWERS = "entropy_reviewers"
SCHEMA = "sovereign.native-committee-handoff.v1"
BOUNDED_SCHEMA = "sovereign.native-committee-handoff.v2"
SIZED_SCHEMAS = (BOUNDED_SCHEMA, managed_registry.SCHEMA)
COMMIT = "commit_committee_entropy"
ROTATE = "rotate_committee"
OPERATIONS = {
    COMMIT: {"kind", "selection_epoch", "seed"},
    ROTATE: {"kind", "selection_epoch", "proofs", "members"},
}
ENTROPY = "entropy"
SIZING_FIELDS = {"committee_size", "sizing_evidence"}
_SEED = re.compile(r"[0-9a-f]{64}")
_PIN = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


def configure(ledger, genesis, state, seen_keys, admitted):
    from .validator_registry import EMPTY

    if dynamic_roster_policy.FIELD not in state:
        raise LedgerError("committee handoff requires the governed native roster policy")
    enrollment = _object(genesis[FIELD], label="committee handoff enrollment")
    schema = enrollment.get("schema")
    if schema not in (SCHEMA, *SIZED_SCHEMAS):
        raise LedgerError("unknown native committee handoff enrollment")
    size_field = "maximum_committee_size" if schema in SIZED_SCHEMAS else "committee_size"
    fields = {"schema", "registry", size_field, "minimum_domains", REVIEWERS}
    if schema == managed_registry.SCHEMA:
        fields.add("founding_operators")
    _object(enrollment, fields, "committee handoff enrollment")
    size = _integer(enrollment[size_field], VALIDATORS, SOV_DYNAMIC_ROSTER_LIMIT, size_field)
    _integer(enrollment["minimum_domains"], 1, size, "committee domain minimum")
    registry = _object(enrollment["registry"], {"count", "root"}, "authenticated registry summary")
    _integer(registry["count"], VALIDATORS if schema == managed_registry.SCHEMA else size,
             label="authenticated registry size")
    if (type(registry["root"]) is not str or not _PIN.fullmatch(registry["root"]) or registry["root"] == EMPTY):
        raise LedgerError("committee handoff requires an independently reviewed registry root")
    reviewers = _object(enrollment[REVIEWERS], label="independent committee entropy reviewers")
    if len(reviewers) not in (4, 7):
        raise LedgerError("committee entropy must use an enrolled independent quorum")
    existing = state["validator_roster_reviewers"]
    for name, policy in reviewers.items():
        _identifier(name, "committee entropy reviewer")
        if name in existing or name == "governance" or founder_authority.protects_identity(state, name):
            raise LedgerError("committee entropy reviewers require disjoint identities")
        ledger._policy(policy, state["retired_families"], expected_version=1, admitted=admitted)
        if policy["threshold"] != len(PQ_ONLY_ALGORITHMS) or set(policy["keys"]) != set(PQ_ONLY_ALGORITHMS):
            raise LedgerError("committee entropy review requires both native post-quantum families")
        ledger._unique_genesis_keys(policy, seen_keys)
    check_governed_size(enrollment, state[dynamic_roster_policy.FIELD])
    if schema == managed_registry.SCHEMA:
        state[managed_registry.FIELD] = managed_registry.bootstrap(ledger, genesis, enrollment, state)
    return {**deepcopy(enrollment), "policy": digest("native-committee-handoff-policy-v1", enrollment),
            "selection_epoch": 0, "pending_entropy": None, "latest_election": None}


def _governed_size_range(record, policy):
    size = record.get("committee_size")
    enrolled_minimum = record["minimum_domains"] if size is None else size
    enrolled_maximum = record["maximum_committee_size"] if size is None else size
    if record["schema"] == managed_registry.SCHEMA:
        enrolled_maximum = min(enrolled_maximum, record["registry"]["count"])
    return max(enrolled_minimum, policy["minimum_active"]), min(enrolled_maximum, policy["maximum_active"])


def check_governed_size(record, governed):
    pending = governed["pending"]
    policies = [governed["active"]] if pending is None else [governed["active"], pending["policy"]]
    for policy in policies:
        minimum, maximum = _governed_size_range(record, policy)
        if minimum > maximum:
            raise LedgerError("committee sizes do not intersect the certified roster policy bounds")


def signing_policy_commitment(role, policy):
    return digest("native-committee-signing-policy-v1", {"role": role, "policy": policy})


def operator_commitment(evidence, payee):
    return digest("native-committee-operator-v1", {"review": evidence, "payee": payee})


def entropy_message(ledger, body):
    """Bind the separate entropy quorum to one seed and exact certified parent."""
    change = body["payload"]["change"]
    enrollment = ledger._state.get(FIELD)
    if (enrollment is None or body.get("kind") != SOV_DYNAMIC_ROSTER_OPERATION or change.get("kind") != COMMIT
            or body.get("chain_id") != ledger.chain_id
            or body.get("policy_version") != ledger._state["epoch"]):
        raise LedgerError("committee entropy signatures require their enrolled chain and epoch")
    return b"SOVEREIGN/committee-entropy/v1\x00" + canonical({
        "parent": ledger.tip, "policy": enrollment["policy"], "transaction": body,
    })


def verify_entropy(ledger, state, body, approvals):
    reviewers = state[FIELD][REVIEWERS]
    _object(approvals, label="independent committee entropy approvals")
    if len(approvals) != 2 * len(reviewers) // 3 + 1 or set(approvals) - set(reviewers):
        raise LedgerError("committee seed requires a separate enrolled entropy quorum")
    message = entropy_message(ledger, body)
    for name, signatures in approvals.items():
        ledger._authorize(reviewers[name], signatures, message, state["retired_families"], exclude_retired=True)


# An explicit governed eligibility commitment for the disposable rotating TEST ladder.
# Registry membership, vote rights at other epochs and historical replay remain unchanged.
STANDBY_RULE = digest("rotating-test-eligibility-v1", {"epoch": 2, "exclude": "outgoing"})


# Only fresh ladder fixtures enroll this version. A seat chosen at epoch N
# signs the two outgoing duties of N+1. Selection never counts as a vote.
COVERAGE_RULE = digest("rotating-test-eligibility-v2", {
    "cutover": STANDBY_RULE, "first_duty_epoch": 3, "priority": "unassigned-first-cycle",
})


# The separate TEST commitment prevents reinterpretation of prior campaigns.
SINGLE_POOL_COVERAGE = digest("single-pool-test-eligibility-v1", COVERAGE_RULE)


def coverage_enabled(ledger, state):
    from . import native_federation
    if not ledger.committee_test:
        return False
    rule = state[dynamic_roster_policy.FIELD]["active"]["eligibility_rules"]
    return ((native_federation.rotating(ledger._genesis) and rule == COVERAGE_RULE)
            or (native_federation.FIELD not in ledger._genesis and rule == SINGLE_POOL_COVERAGE))


def outstanding(ledger, state, epoch):
    if epoch <= 2 or not coverage_enabled(ledger, state):
        return ()
    record = state[FIELD]
    previous = record["latest_election"]
    if (previous is None or previous["selection_epoch"] != epoch - 1
            or previous.get("registry") != record["registry"]):
        # A different registry needs its own coverage proof. Never reuse a rank.
        return ()
    return tuple(previous.get("outstanding", ()))


def exclusions(ledger, state, epoch):
    from .native_federation import rotating
    from .validator_registry import outgoing_ordinals

    if epoch != 2 or not ledger.committee_test:
        return ()
    if not (coverage_enabled(ledger, state) or (rotating(ledger._genesis)
            and state[dynamic_roster_policy.FIELD]["active"]["eligibility_rules"] == STANDBY_RULE)):
        return ()
    record = state[FIELD]
    if record["schema"] != managed_registry.SCHEMA:
        raise LedgerError("standby selection requires an authenticated managed registry")
    eligible = (role for role, row in state[managed_registry.FIELD].items() if not row["exited"])
    try:
        return outgoing_ordinals(record["registry"], eligible, state["validators"])
    except ValueError as error:
        raise LedgerError(str(error)) from None


def prepare_entropy(ledger, state, change):
    record = state[FIELD]
    if record["pending_entropy"] is not None:
        raise LedgerError("the next committee seed is already certified and cannot be redrawn")
    governed = state[dynamic_roster_policy.FIELD]
    if governed["pending"] is not None:
        raise LedgerError("committee entropy requires the effective roster policy to remain fixed through selection")
    epoch = record["selection_epoch"] + 1
    _integer(change["selection_epoch"], epoch, epoch, "next committee selection epoch")
    if type(change["seed"]) is not str or not _SEED.fullmatch(change["seed"]):
        raise LedgerError("committee seed must be an independently reviewed exact commitment")
    # The drawn ranks stay bound to this precursor even if more blocks certify
    # before the outgoing roster finalizes the handoff.
    pending = {
        "selection_epoch": epoch, "parent": ledger.tip, "seed": change["seed"],
        "policy": digest("native-committee-selection-policy-v1", [record["policy"], governed["active"]]),
    }
    if record["schema"] in SIZED_SCHEMAS:
        minimum, maximum = _governed_size_range(record, governed["active"])
        _integer(change["committee_size"], minimum, maximum, "approved next committee size")
        evidence = change["sizing_evidence"]
        if type(evidence) is not str or not _PIN.fullmatch(evidence):
            raise LedgerError("committee sizing requires independently reviewed operating evidence")
        pending.update(committee_size=change["committee_size"], sizing_evidence=evidence)
    if record["schema"] == managed_registry.SCHEMA:
        pending["registry"] = record["registry"].copy()
    blocked = exclusions(ledger, state, epoch)
    if blocked and record["registry"]["count"] - len(blocked) < change["committee_size"]:
        raise LedgerError("insufficient eligible standby validators for the disjoint handoff")
    return {**record, "pending_entropy": pending}


def selection(ledger, state, change, operators):
    """Verify only the bounded proof for the precommitted draw, without trying another."""
    from .validator_registry import verify_committee

    record = state[FIELD]
    seed = record["pending_entropy"]
    if seed is None:
        raise LedgerError("committee rotation requires previously certified selection entropy")
    epoch = record["selection_epoch"] + 1
    _integer(change["selection_epoch"], epoch, epoch, "next committee selection epoch")
    governed = state[dynamic_roster_policy.FIELD]["active"]
    policy = digest("native-committee-selection-policy-v1", [record["policy"], governed])
    if seed["selection_epoch"] != epoch or seed["policy"] != policy:
        raise LedgerError("certified selection entropy differs from the governing policy and epoch")
    if record["schema"] == managed_registry.SCHEMA and seed["registry"] != record["registry"]:
        raise LedgerError("certified selection entropy names a different eligible registry")
    blocked = exclusions(ledger, state, epoch)
    priority = outstanding(ledger, state, epoch)
    try:
        records = verify_committee(
            record["registry"], change["proofs"], size=seed.get("committee_size", record.get("committee_size")),
            chain_id=ledger.chain_id,
            parent=seed["parent"], policy=policy, epoch=epoch, seed=seed["seed"],
            minimum_domains=max(record["minimum_domains"], governed["minimum_fault_domains"]),
            excluded=blocked, priority=priority,
        )
    except ValueError as error:
        raise LedgerError(str(error)) from None
    names = {entry["role"] for entry in records}
    if blocked and names.intersection(state["validators"]):
        raise LedgerError("standby committee contains an outgoing validator")
    members = _object(change["members"], names, "selected committee member policies and payouts")
    _object(operators, names, "selected committee operator evidence")
    validators, payees, keys = {}, {}, set()
    for entry in records:
        managed_registry.check_selected(state, entry)
        role = entry["role"]
        evidence = _object(operators[role], {"eligibility", "custody", "fault_domain", "transport"},
                           "selected committee operator review")
        member = _object(members[role], {"policy", "payee"}, "selected committee member")
        payee = _identifier(member["payee"], "selected committee payout account")
        if (entry["enrollment"] != operator_commitment(evidence, payee)
                or entry["fault_domain"] != evidence["fault_domain"] or entry["transport"] != evidence["transport"]):
            raise LedgerError("selected member's operator, payee or transport differs from its authenticated registry entry")
        policy = member["policy"]
        if entry["signing_policy"] != signing_policy_commitment(role, policy):
            raise LedgerError("selected member's signing policy differs from its authenticated registry entry")
        if (role in state["accounts"] or role in state["governors"] or role in state["retired_validators"]
                or role in state["retired_governors"] or role in record[REVIEWERS]
                or role in state["validator_roster_reviewers"] or role == "governance"
                or founder_authority.protects_identity(state, role)):
            raise LedgerError("selected member identity is retired or reserved in another authorized role")
        ledger._policy(policy, state["retired_families"], admitted=PQ_ONLY_ALGORITHMS)
        ledger._ensure_distinct_keys(state, policy, validator=role)
        if keys.intersection(policy["keys"].values()):
            raise LedgerError("selected committee requires distinct signing credentials")
        keys.update(policy["keys"].values())
        old = state["validators"].get(role)
        if old is not None and (old != policy or state["validator_payees"][role] != payee):
            raise LedgerError("committee rotation cannot change an incumbent's tied credential or payee")
        validators[role], payees[role] = policy, payee
    next_state = {**state, "validator_payees": payees}
    for role, payee in payees.items():
        ledger._check_payee(next_state, role, payee)
    latest = seed
    if (epoch == 2 or priority) and coverage_enabled(ledger, state):
        pool = range(record["registry"]["count"]) if epoch == 2 else priority
        # Only verified ordinals can leave the outstanding assignment set.
        remaining = sorted(set(pool).difference(p["ordinal"] for p in change["proofs"]))
        if remaining:
            latest = {**seed, "outstanding": remaining}
    return validators, payees, {**record, "selection_epoch": epoch, "pending_entropy": None, "latest_election": latest}
