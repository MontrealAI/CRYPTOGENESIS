"""Verify an explicitly enrolled SOV roster transition on a certified history."""

from copy import deepcopy
from dataclasses import dataclass
import re

from . import dynamic_roster_policy, financial_gate, founder_authority, founder_continuity
from . import native_committee_handoff as committee_handoff
from . import roster_funding, sov_constitution
from . import validator_registry_governance as managed_registry
from .codec import canonical, digest
from .ledger import (
    LedgerError, PQ_ONLY_ALGORITHMS, SOV_DYNAMIC_ROSTER_LIMIT, SOV_DYNAMIC_ROSTER_OPERATION,
    SUSTAINED_ROUND_PROFILE, VALIDATORS, _identifier, _object,
)


REVIEW_POLICY = "validator_roster_review"
REVIEWERS = "validator_roster_reviewers"
TEST_REVIEW_SCHEMA = "sovereign.valueless-committee-review.v1"
LEGACY_OPERATIONS = {"add_validator", "retire_validator", "replace_validator", "rotate_validator", "set_validator_payee"}
REVIEW_SCOPE = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
TOPOLOGY_SCOPE = re.compile(r"[0-9a-f]{64}")
PROOF_FIELDS = {"parent", "handoff", "review", "possession", "payee"}
PROOF_PURPOSES = (PROOF_FIELDS - {"parent"}) | {"prior_possession"}
_CHANGE_FIELDS = {
    "add": {"kind", "operator", "policy", "payee"},
    "retire": {"kind", "operator"},
    "replace": {"kind", "operator", "incoming", "policy", "payee"},
    "rotate": {"kind", "operator", "policy"},
    "set_payee": {"kind", "operator", "payee"},
    **dynamic_roster_policy.OPERATIONS,
    **committee_handoff.OPERATIONS,
    **managed_registry.OPERATIONS,
    managed_registry.ROTATE_TEST_KEYS: managed_registry.TEST_ROTATION_FIELDS,
}


@dataclass(frozen=True)
class Plan:
    validators: dict
    payees: dict
    removed: str | None
    revoked_keys: set[str]
    possession_policy: dict | None
    payee_policy: dict | None
    governed_policy: dict | None
    funding_schedule: dict | None
    committee: dict | None
    registry_reservations: dict | None
    prior_possession_policy: dict | None = None


def check_profile(genesis):
    founder = genesis.get("founder_authority")
    if (genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
            or genesis.get("native_asset") != {"symbol": "SOV", "decimals": 9}
            or not {"financial_authority", "validator_economics", REVIEW_POLICY} <= set(genesis)
            or type(founder) is not dict or founder.get("schema") not in (founder_continuity.SCHEMA, founder_continuity.ATOMIC)):
        raise LedgerError("dynamic SOV roster requires the separate chartered financial profile and review policy")


def committee_test_fields(genesis):
    required = {REVIEW_POLICY, dynamic_roster_policy.FIELD, committee_handoff.FIELD}
    if (genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
            or genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}
            or not required | {"validator_economics", "governors", "native_fees"} <= genesis.keys()
            or {"financial_authority", "founder_authority", "evolution_registry", roster_funding.FIELD}.intersection(genesis)):
        raise LedgerError("TEST committee rotation requires a separate governed valueless genesis")
    enrollment = _object(genesis[committee_handoff.FIELD], label="valueless managed committee enrollment")
    if enrollment.get("schema") != managed_registry.SCHEMA:
        raise LedgerError("TEST committee rotation requires the managed registry")
    return required


def configure_committee_test(ledger, genesis, state, seen_keys, admitted):
    policy = _object(genesis[REVIEW_POLICY], {"schema", "authorities"}, "TEST roster review")
    if policy["schema"] != TEST_REVIEW_SCHEMA:
        raise LedgerError("TEST committee requires the valueless roster review schema")
    _configure(ledger, genesis, state, policy, seen_keys, admitted)


def configure(ledger, genesis, state, seen_keys, admitted):
    """Retain the existing genesis-pinned financial authorities for roster reviews."""
    policy = _object(genesis[REVIEW_POLICY], {"schema", "founder", "authorities", "monetary_terms"},
                     "dynamic roster financial review policy")
    founder = genesis["founder_authority"]
    if (policy["schema"] != financial_gate.DYNASTY_POLICY
            or financial_gate.policy_pin(policy) != genesis["financial_authority"]
            or policy["founder"] != {field: founder[field] for field in ("identity", "policy")}):
        raise LedgerError("dynamic roster review policy differs from the genesis-pinned financial authority")
    terms = _object(policy["monetary_terms"], {"schema", "document", "allocation_accounts"},
                    "dynamic roster monetary terms")
    if terms["allocation_accounts"] != founder["allocation_accounts"]:
        raise LedgerError("dynamic roster monetary terms differ from constitutional allocations")
    sov_constitution.verify_terms(genesis, terms, terms["document"])
    _configure(ledger, genesis, state, policy, seen_keys, admitted)


def _configure(ledger, genesis, state, policy, seen_keys, admitted):
    reviewers = _object(policy["authorities"], label="independent roster reviewers")
    if len(reviewers) not in (4, 7):
        raise LedgerError("dynamic roster reviews require four or seven pre-enrolled financial authorities")
    for entry in state["validators"].values():
        _check_pq_pair(entry)
    for identity, entry in reviewers.items():
        _identifier(identity, "independent roster reviewer")
        ledger._policy(entry, state["retired_families"], expected_version=1, admitted=admitted)
        _check_pq_pair(entry)
        ledger._unique_genesis_keys(entry, seen_keys)
    state[REVIEWERS] = deepcopy(reviewers)
    if dynamic_roster_policy.FIELD in genesis:
        state[dynamic_roster_policy.FIELD] = dynamic_roster_policy.configure(
            genesis[dynamic_roster_policy.FIELD], state["validators"],
        )
    if roster_funding.FIELD in genesis:
        state[roster_funding.FIELD] = roster_funding.configure(genesis)
    if committee_handoff.FIELD in genesis:
        state[committee_handoff.FIELD] = committee_handoff.configure(ledger, genesis, state, seen_keys, admitted)
    verify_review_identities(state)


def verify_review_identities(state):
    entropy = state.get(committee_handoff.FIELD, {}).get(committee_handoff.REVIEWERS, {})
    for name in (*state[REVIEWERS], *entropy):
        if (name == "governance" or founder_authority.protects_identity(state, name)
                or any(name in state[group] for group in
                       ("accounts", "validators", "governors", "retired_validators", "retired_governors"))):
            raise LedgerError("roster reviewers require identities independent from native operators and custody")
    if managed_registry.FIELD in state:
        managed_registry.verify_role_separation(state)


def _check_pq_pair(policy):
    if policy["threshold"] != len(PQ_ONLY_ALGORITHMS) or set(policy["keys"]) != set(PQ_ONLY_ALGORITHMS):
        raise LedgerError("dynamic roster policies require both native post-quantum families")


def _new_policy(ledger, state, policy, *, prior=None, operator=None):
    ledger._policy(policy, state["retired_families"], expected_version=1 if prior is None else prior["version"] + 1,
                   admitted=PQ_ONLY_ALGORITHMS)
    _check_pq_pair(policy)
    ledger._ensure_distinct_keys(state, policy, validator=operator)
    return policy


def _check_entrant(state, name):
    if (name == "governance" or founder_authority.protects_identity(state, name)
            or any(name in state[group] for group in (
                "accounts", "validators", "governors", "retired_validators", "retired_governors", REVIEWERS))):
        raise LedgerError("incoming validator requires a fresh independent identity")


def plan(ledger, state, payload):
    """Validate the declared action and exact budget against the resulting roster."""
    current = state.get(dynamic_roster_policy.FIELD)
    fields = {"change", "review_evidence", "topology_sha256"}
    if ledger.dynamic_sov_roster:
        fields.add("budget")
    if current is not None:
        fields.add(dynamic_roster_policy.OPERATORS)
    _object(payload, fields, "dynamic roster intent")
    if (type(payload["review_evidence"]) is not str or not REVIEW_SCOPE.fullmatch(payload["review_evidence"])
            or type(payload["topology_sha256"]) is not str or not TOPOLOGY_SCOPE.fullmatch(payload["topology_sha256"])):
        raise LedgerError("dynamic roster requires exact independent review and transport commitments")
    change = _object(payload["change"], label="roster change")
    kind = change.get("kind")
    if type(kind) is not str or kind not in _CHANGE_FIELDS:
        raise LedgerError("unsupported dynamic roster operation")
    committee = state.get(committee_handoff.FIELD)
    change_fields = _CHANGE_FIELDS[kind]
    if (kind == committee_handoff.COMMIT and committee is not None
            and committee["schema"] in committee_handoff.SIZED_SCHEMAS):
        change_fields = change_fields | committee_handoff.SIZING_FIELDS
    _object(change, change_fields, "roster change")
    height = ledger.height + 1
    next_committee = None
    registry_reservations = None
    prior_possession = None
    removed, revoked, possession, payee = None, set(), None, None
    validators = state["validators"].copy()
    payees = state["validator_payees"].copy()
    if committee is not None:
        current = dynamic_roster_policy.effective(current, height)
        state = {**state, dynamic_roster_policy.FIELD: current}
    if kind == managed_registry.ROTATE_TEST_KEYS:
        registry, registry_reservations, prior_possession, revoked = managed_registry.rotate_test_keys(
            ledger, state, committee, change)
        possession = validators[change["role"]] = change["signing_policy"]
        next_committee = {**committee, "registry": registry}
    elif kind in managed_registry.OPERATIONS:
        edit = managed_registry.prepare(ledger, state, committee, change)
        next_committee = {**committee, "registry": edit.registry}
        registry_reservations = edit.reservations
        possession, payee = edit.possession_policy, edit.payee_policy
    elif kind in committee_handoff.OPERATIONS:
        if committee is None:
            raise LedgerError("native committee handoff is not enrolled")
        if kind == committee_handoff.COMMIT:
            next_committee = committee_handoff.prepare_entropy(ledger, state, change)
        else:
            validators, payees, next_committee = committee_handoff.selection(
                ledger, state, change, payload[dynamic_roster_policy.OPERATORS],
            )
    elif kind in dynamic_roster_policy.OPERATIONS:
        if current is None:
            raise LedgerError("governed roster policy is not enrolled")
        if committee is not None and committee["pending_entropy"] is not None:
            raise LedgerError("governed roster policy cannot change during a certified committee draw")
    else:
        if committee is not None:
            raise LedgerError("this committee profile requires a certified registry selection for roster changes")
        name = _identifier(change["operator"], "validator")
        old = state["validators"].get(name)
        if kind == "add":
            _check_entrant(state, name)
        elif old is None:
            raise LedgerError("roster change operator must be an active validator")
    if (committee is not None and kind != committee_handoff.ROTATE
            and payload[dynamic_roster_policy.OPERATORS] != current[dynamic_roster_policy.OPERATORS]):
        raise LedgerError("committee operator evidence changes require a certified selection")
    if kind in ("replace", "retire"):
        removed = name
        revoked = set(validators.pop(name)["keys"].values())
        del payees[name]
    if kind in ("add", "replace"):
        incoming = _identifier(change["incoming"], "incoming validator") if kind == "replace" else name
        _check_entrant(state, incoming)
        possession = validators[incoming] = _new_policy(ledger, state, change["policy"])
        ledger._check_payee(state, name, change["payee"])
        payees[incoming] = change["payee"]
        payee = state["accounts"][change["payee"]]["policy"]
    elif kind == "rotate":
        possession = validators[name] = _new_policy(ledger, state, change["policy"], prior=old, operator=name)
        revoked = set(old["keys"].values()) - set(possession["keys"].values())
        if not revoked:
            raise LedgerError("validator rotation requires a changed credential")
    elif kind == "set_payee":
        ledger._check_payee(state, name, change["payee"])
        if change["payee"] == payees[name]:
            raise LedgerError("roster payout update requires a changed account")
        payees[name] = change["payee"]
        payee = state["accounts"][change["payee"]]["policy"]

    if not VALIDATORS <= len(validators) <= SOV_DYNAMIC_ROSTER_LIMIT:
        raise LedgerError("dynamic SOV roster is outside its native quorum bounds")
    governed = (dynamic_roster_policy.plan(current, change, validators, payload[dynamic_roster_policy.OPERATORS],
                                          height=height) if current is not None else None)
    if committee is not None:
        committee_handoff.check_governed_size(committee if next_committee is None else next_committee, governed)
    payments = (sov_constitution.verified_roster_payments(
        ledger._genesis, ledger.chain_id, state, payees, payload["budget"], height=height,
    ) if ledger.dynamic_sov_roster else ())
    if payments and committee is not None:
        if kind != committee_handoff.ROTATE:
            raise LedgerError("a certified committee rotation is required to allocate roster reserve support")
        if roster_funding.FIELD not in state:
            raise LedgerError("committee reserve support requires enrolled liability continuity")
    funding = None
    if payments and roster_funding.FIELD in state:
        funding = roster_funding.propose(
            state[roster_funding.FIELD], payments, chain_id=ledger.chain_id, height=height,
            mandate=payload["budget"]["reserve_mandate"], budget=_budget_commitment(payload),
            fee=ledger._genesis["native_fees"]["transfer"],
        )
    return Plan(validators, payees, removed, revoked, possession, payee, governed, funding, next_committee,
                registry_reservations, prior_possession)


def _budget_commitment(payload):
    return digest("dynamic-sov-roster-budget-v2", payload["budget"])


def message(ledger, body, purpose):
    """Return the purpose-specific signing bytes for the exact certified head."""
    if (not ledger.governed_roster or body.get("kind") != SOV_DYNAMIC_ROSTER_OPERATION
            or body.get("chain_id") != ledger.chain_id or body.get("policy_version") != ledger._state["epoch"]
            or purpose not in PROOF_PURPOSES):
        raise LedgerError("roster proof requires the enrolled chain, epoch and purpose")
    if purpose == "prior_possession" and (not ledger.committee_test or
            body["payload"]["change"]["kind"] != managed_registry.ROTATE_TEST_KEYS):
        raise LedgerError("predecessor key possession is reserved for active TEST key rotation")
    return (b"SOVEREIGN/dynamic-native-roster/v1/" + purpose.encode("ascii") + b"\x00"
            + canonical({"parent": ledger.tip, "epoch": ledger._state["epoch"], "transaction": body}))


def proof_fields(body):
    kind = body["payload"]["change"]["kind"]
    if kind == committee_handoff.COMMIT:
        return PROOF_FIELDS | {committee_handoff.ENTROPY}
    if kind == managed_registry.ROTATE_TEST_KEYS:
        return PROOF_FIELDS | {"prior_possession"}
    return PROOF_FIELDS


def apply(ledger, state, item, planned):
    """Authorize the next roster and exact economics before publishing the new epoch."""
    body, proof = item["body"], item["proof"]
    _object(proof, proof_fields(body), "dynamic roster proof")
    kind = body["payload"]["change"]["kind"]
    if proof["parent"] != ledger.tip:
        raise LedgerError("dynamic roster requires the current certified parent")
    retired = state["retired_families"]
    if kind in managed_registry.OPERATIONS:
        if proof["handoff"] != {}:
            raise LedgerError("registry edits use current finality without a committee handoff")
    else:
        ledger._quorum({"validators": planned.validators, "retired_families": retired},
                       proof["handoff"], message(ledger, body, "handoff"), retirement=retired)
    reviewers = state[REVIEWERS]
    _object(proof["review"], label="dynamic roster review signatures")
    if len(proof["review"]) != 2 * len(reviewers) // 3 + 1 or set(proof["review"]) - set(reviewers):
        raise LedgerError("dynamic roster requires an independent financial review quorum")
    review_bytes = message(ledger, body, "review")
    for name, signatures in proof["review"].items():
        ledger._authorize(reviewers[name], signatures, review_bytes, retired, exclude_retired=True)
    if kind == committee_handoff.COMMIT:
        committee_handoff.verify_entropy(ledger, state, body, proof[committee_handoff.ENTROPY])
    if kind == managed_registry.ROTATE_TEST_KEYS:
        ledger._authorize(planned.prior_possession_policy, proof["prior_possession"],
                          message(ledger, body, "prior_possession"), retired, all_keys=True)
    if kind == committee_handoff.ROTATE:
        entrants = planned.validators.keys() - state["validators"].keys()
        _object(proof["possession"], entrants - proof["handoff"].keys(), "remaining incoming committee key proofs")
        _object(proof["payee"], entrants, "incoming committee payee consents")
        possession_bytes = message(ledger, body, "possession")
        payee_bytes = message(ledger, body, "payee")
        for name, signatures in proof["possession"].items():
            ledger._authorize(planned.validators[name], signatures, possession_bytes, retired, all_keys=True)
        for name, signatures in proof["payee"].items():
            policy = state["accounts"][planned.payees[name]]["policy"]
            ledger._authorize(policy, signatures, payee_bytes, retired, all_keys=True)
    else:
        for purpose, policy in (("possession", planned.possession_policy), ("payee", planned.payee_policy)):
            if policy is None:
                if proof[purpose] != {}:
                    raise LedgerError(f"unexpected dynamic roster {purpose} authorization")
            else:
                ledger._authorize(policy, proof[purpose], message(ledger, body, purpose), retired, all_keys=True)
    if planned.removed is not None:
        state["retired_validators"] = sorted([*state["retired_validators"], planned.removed])
    revoked = {digest("revoked-validator-key", key) for key in planned.revoked_keys}
    state["revoked_validator_keys"] = sorted(revoked.union(state["revoked_validator_keys"]))
    state["validators"] = planned.validators
    state["validator_payees"] = planned.payees
    state["reward_cursor"] %= len(planned.payees)
    if planned.governed_policy is not None:
        state[dynamic_roster_policy.FIELD] = planned.governed_policy
    if planned.funding_schedule is not None:
        state[roster_funding.FIELD]["outstanding"] = planned.funding_schedule
    if planned.committee is not None:
        state[committee_handoff.FIELD] = planned.committee
    if planned.registry_reservations is not None:
        state[managed_registry.FIELD] = planned.registry_reservations
    if committee_handoff.FIELD in state and kind not in (committee_handoff.ROTATE, managed_registry.ROTATE_TEST_KEYS):
        return
    state["validator_roster_scope"] = {
        "epoch": state["epoch"] + 1,
        "budget": _budget_commitment(body["payload"]) if ledger.dynamic_sov_roster else None,
        "review_evidence": body["payload"]["review_evidence"],
        "topology_sha256": body["payload"]["topology_sha256"],
    }
