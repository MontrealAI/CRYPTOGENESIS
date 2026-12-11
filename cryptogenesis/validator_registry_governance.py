"""Govern eligible native validators separately from active consensus seats."""

from collections import Counter
from dataclasses import dataclass

from . import dynamic_roster_policy, founder_authority, founder_continuity, roster_funding, validator_registry
from .codec import digest
from .ledger import LedgerError, PQ_ONLY_ALGORITHMS, _identifier, _object
from .state_pages import VALIDATOR_RESERVATIONS


SCHEMA = "sovereign.native-committee-handoff.v3"
FIELD = VALIDATOR_RESERVATIONS
REGISTER = "register_eligible_validator"
EXIT = "exit_eligible_validator"
ROTATE_TEST_KEYS = "rotate_active_test_validator_keys"
_UPDATE_FIELDS = {"kind", "role", "prior_registry", "proof", "signing_policy"}
TEST_ROTATION_FIELDS = _UPDATE_FIELDS
OPERATIONS = {
    REGISTER: _UPDATE_FIELDS | {"operator", "operator_evidence", "payee"},
    EXIT: _UPDATE_FIELDS,
}
_ROW_FIELDS = {"key_fingerprints", "payee", "transport", "member", "exited"}


@dataclass(frozen=True)
class Edit:
    registry: dict
    reservations: dict
    possession_policy: dict
    payee_policy: dict


def _pin(value):
    return type(value) is str and validator_registry.PIN.fullmatch(value) is not None


def _fingerprints(keys):
    return sorted(digest("revoked-validator-key", key) for key in keys)


def _reserved_row(member, policy, payee):
    return {
        "key_fingerprints": _fingerprints(policy["keys"].values()),
        "payee": payee,
        "transport": member["transport"],
        "member": validator_registry.member_commitment(member),
        "exited": False,
    }


def member_record(role, policy, operator, evidence, payee):
    from .native_committee_handoff import operator_commitment, signing_policy_commitment

    _object(evidence, {"eligibility", "custody", "fault_domain", "transport"}, "eligible validator operator review")
    if not _pin(operator) or any(not _pin(value) for value in evidence.values()):
        raise LedgerError("registry enrollment requires exact operator, eligibility, custody and transport commitments")
    return {
        "role": role, "signing_policy": signing_policy_commitment(role, policy), "operator": operator,
        "fault_domain": evidence["fault_domain"], "transport": evidence["transport"],
        "enrollment": operator_commitment(evidence, payee),
    }


def bootstrap(ledger, genesis, enrollment, state):
    validators = state["validators"]
    operators = _object(enrollment["founding_operators"], set(validators), "founding registry operators")
    evidence = state[dynamic_roster_policy.FIELD][dynamic_roster_policy.OPERATORS]
    payees = state["validator_payees"]
    registry = validator_registry.ValidatorRegistry()
    rows = {}
    for role, policy in validators.items():
        payee = payees[role]
        member = member_record(role, policy, operators[role], evidence[role], payee)
        registry = registry.add(member)
        rows[role] = _reserved_row(member, policy, payee)
    if max(Counter(operators.values()).values()) > (len(validators) - 1) // 3:
        raise LedgerError("founding registry operator concentration exceeds the native fault budget")
    if registry.summary != enrollment["registry"]:
        raise LedgerError("managed registry must begin with exactly the reviewed founding validators")
    for role, payee in payees.items():
        ledger._check_payee(state, role, payee, genesis=genesis)
    verify_reservations({**state, FIELD: rows}, enrollment)
    return rows


def protect_keys(state, proposed, validator):
    if FIELD not in state:
        return
    fingerprints = set(_fingerprints(proposed))
    for role, row in state[FIELD].items():
        if (role != validator or row["exited"]) and fingerprints.intersection(row["key_fingerprints"]):
            raise LedgerError("key is reserved for an eligible or permanently exited validator")


def verify_role_separation(state):
    rows = state[FIELD]
    protected = state.get(founder_authority.FIELD, {})
    continuity = protected.get(founder_continuity.FIELD, {}).get("designations", {})
    founder_roles = (protected.get("identity"), *protected.get("former_holders", ()),
                     protected.get("contingency", {}).get("identity"),
                     *(plan["identity"] for plan in continuity.values()))
    if (any(role in rows for role in founder_roles)
            or any(rows.keys() & state[group].keys() for group in ("accounts", "governors"))
            or any(role in rows for role in state["retired_governors"])):
        raise LedgerError("role is reserved for an eligible or permanently exited validator")


def verify_reservations(state, enrollment):
    """Check the reservation inventory carried by authenticated state snapshots."""
    rows = _object(state[FIELD], label="native registry reservations")
    registry = _object(enrollment.get("registry"), {"count", "root"}, "managed registry summary")
    if type(registry["count"]) is not int or registry["count"] < 1 or not _pin(registry["root"]):
        raise LedgerError("invalid managed registry summary")
    keys, leaves, payees, transports = set(), set(), set(), set()
    eligible = 0
    for role, row in rows.items():
        _identifier(role, "registry reservation role")
        _object(row, _ROW_FIELDS, "native registry reservation")
        _identifier(row["payee"], "registry reservation payee")
        fingerprints = row["key_fingerprints"]
        if (type(row["exited"]) is not bool or type(fingerprints) is not list or len(fingerprints) != 2
                or any(not _pin(value) for value in (*fingerprints, row["member"], row["transport"]))
                or fingerprints[0] >= fingerprints[1]):
            raise LedgerError("invalid managed registry reservation")
        if (keys.intersection(fingerprints) or row["member"] in leaves or row["transport"] in transports
                or (not row["exited"] and row["payee"] in payees)):
            raise LedgerError("managed registry reservations must be distinct")
        keys.update(fingerprints)
        leaves.add(row["member"])
        transports.add(row["transport"])
        if not row["exited"]:
            payees.add(row["payee"])
            eligible += 1
    if eligible != registry["count"]:
        raise LedgerError("eligible reservations differ from the authenticated registry count")
    for role, policy in state["validators"].items():
        row = rows.get(role)
        if (row is None or row["exited"] or row["payee"] != state["validator_payees"][role]
                or row["key_fingerprints"] != _fingerprints(policy["keys"].values())):
            raise LedgerError("active validators must retain their eligible signing and payout reservations")
    verify_role_separation(state)


def check_selected(state, member):
    if FIELD in state:
        row = state[FIELD].get(member["role"])
        if row is None or row["exited"] or row["member"] != validator_registry.member_commitment(member):
            raise LedgerError("selected validator has no matching eligible registry reservation")


def prepare(ledger, state, enrollment, change):
    if enrollment is None or enrollment["schema"] != SCHEMA:
        raise LedgerError("governed registry updates require the distinct managed native committee profile")
    if enrollment["pending_entropy"] is not None:
        raise LedgerError("eligible registry cannot change during a certified committee draw")
    if change["prior_registry"] != enrollment["registry"]:
        raise LedgerError("registry edit must name the exact certified predecessor root and count")
    role = _identifier(change["role"], "eligible validator role")
    rows = state[FIELD]
    if role in state["validators"]:
        raise LedgerError("registry edits are limited to inactive validator roles")
    policy = change["signing_policy"]
    version = None if ledger.committee_test and change["kind"] == EXIT else 1
    ledger._policy(policy, state["retired_families"], expected_version=version, admitted=PQ_ONLY_ALGORITHMS)
    existing = rows.get(role)
    if change["kind"] == REGISTER:
        if (existing is not None or role == "governance" or founder_authority.protects_identity(state, role)
                or any(role in state[group] for group in ("accounts", "governors", "retired_governors",
                       "retired_validators", "validator_roster_reviewers")) or role in enrollment["entropy_reviewers"]):
            raise LedgerError("eligible validator must use a fresh independent role")
        ledger._ensure_distinct_keys(state, policy)
        payee = _identifier(change["payee"], "eligible validator payout account")
        ledger._check_payee(state, role, payee)
        member = member_record(role, policy, change["operator"], change["operator_evidence"], payee)
        row = _reserved_row(member, policy, payee)
        if any(entry["transport"] == row["transport"]
               or (not entry["exited"] and entry["payee"] == payee) for entry in rows.values()):
            raise LedgerError("eligible registry already reserves this payout account or transport credential")
        previous = None
    else:
        if existing is None or existing["exited"]:
            raise LedgerError("permanent eligible exit requires the registered inactive holder")
        row, member, previous = {**existing, "exited": True}, None, existing["member"]
        if row["key_fingerprints"] != _fingerprints(policy["keys"].values()):
            raise LedgerError("eligible exit must retain the enrolled signing credentials")
        payee = row["payee"]
        if any(item["recipient"] == payee
               for item in state.get(roster_funding.FIELD, {}).get("outstanding", {}).values()):
            raise LedgerError("eligible exit must preserve every unpaid roster commitment")
    try:
        registry = validator_registry.update_commitment(enrollment["registry"], change["proof"], role=role,
                                                        previous=previous, record=member)
    except ValueError as error:
        raise LedgerError(str(error)) from None
    if change["kind"] == EXIT:
        from .native_committee_handoff import signing_policy_commitment

        if change["proof"]["member"]["signing_policy"] != signing_policy_commitment(role, policy):
            raise LedgerError("eligible exit must use the exact registered signing policy")
    return Edit(registry, {**rows, role: row}, policy, state["accounts"][payee]["policy"])


def rotate_test_keys(ledger, state, enrollment, change):
    """Replace one active TEST key pair without changing its identity or transport."""
    from .native_committee_handoff import signing_policy_commitment

    if not ledger.committee_test or enrollment is None or enrollment["schema"] != SCHEMA:
        raise LedgerError("active key rotation requires the separate managed TEST committee profile")
    if enrollment["pending_entropy"] is not None or change["prior_registry"] != enrollment["registry"]:
        raise LedgerError("active key rotation requires the current registry outside a pending draw")
    role = _identifier(change["role"], "active validator role")
    old = state["validators"].get(role)
    if old is None:
        raise LedgerError("active key rotation requires a currently voting role")
    policy = change["signing_policy"]
    ledger._policy(policy, state["retired_families"], expected_version=old["version"] + 1, admitted=PQ_ONLY_ALGORITHMS)
    ledger._ensure_distinct_keys(state, policy, validator=role)
    revoked = set(old["keys"].values())
    if revoked.intersection(policy["keys"].values()):
        raise LedgerError("active TEST key rotation must replace both certified credentials")
    rows = state[FIELD]
    previous = rows[role]
    prior = _object(change["proof"], {"ordinal", "member", "path"}, "active key rotation predecessor")
    member = _object(prior["member"], label="active key rotation predecessor member")
    if member.get("signing_policy") != signing_policy_commitment(role, old):
        raise LedgerError("active key rotation differs from the enrolled signing policy")
    record = {**member, "signing_policy": signing_policy_commitment(role, policy)}
    try:
        registry = validator_registry.update_commitment(enrollment["registry"], prior, role=role,
                                                        previous=previous["member"], record=record)
    except ValueError as error:
        raise LedgerError(str(error)) from None
    return registry, {**rows, role: _reserved_row(record, policy, previous["payee"])}, old, revoked
