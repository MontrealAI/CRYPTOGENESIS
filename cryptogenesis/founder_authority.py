"""Genesis-enrolled founder authority enforced by the certified ledger."""

from copy import deepcopy
import re

from . import founder_continuity, reserve_mandates
from .codec import canonical, digest
from .ledger import (
    MAX_TRANSACTIONS, SOV_DYNAMIC_ROSTER_OPERATION, LedgerError,
    _TX_FIELDS, _identifier, _integer, _object, tx_message,
)
from .sov_constitution import ALLOCATION_BPS, DECIMALS, OPENING_ATOMS

FIELD = "founder_authority"
SCHEMA = "sovereign.founder-authority.v1"
KIND = "founder_decision"
SUCCESSOR = "operational_successor"
ACTIVATE_SUCCESSOR = "activate_operational_successor"
DEPLOYMENT = "operational_deployment"
CUSTODY = frozenset({"rotate", "recover", "set_recovery", "clear_recovery"})
SPENDING = frozenset({"transfer", "sponsor_account"})
# A new ledger governance kind must be explicitly enrolled here before it
# can receive a Founder permit or execute under this constitution.
GOVERNED_ACTIONS = frozenset({
    "retire_family", "rotate_validator", "replace_validator",
    "rotate_governor", "replace_governor", "set_validator_payee", SOV_DYNAMIC_ROSTER_OPERATION,
})
SUCCESSOR_FIELDS = frozenset({"predecessor", "release", "topology_sha256", "release_manifest_sha256"})
COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
SHA256 = re.compile(r"[0-9a-f]{64}")
SOURCE = re.compile(r"[0-9a-f]{40}")
DOMAIN = b"SOVEREIGN/constitutional-founder/"
ROTATIONS = frozenset({"rotate", "succeed"})
CONTINGENCY_DECISIONS = frozenset({"designate_contingency", "cancel_contingency", "recover_contingency"})


def configure(ledger, genesis, state, seen_keys, admitted):
    entry = _object(genesis[FIELD], label="founder authority")
    schema = entry.get("schema")
    if "constitutional_test" in genesis:
        from .constitutional_test import check
        check(genesis)
    elif (schema not in (SCHEMA, reserve_mandates.SCHEMA, founder_continuity.SCHEMA, founder_continuity.ATOMIC)
            or genesis.get("native_asset") != {"symbol": "SOV", "decimals": DECIMALS}):
        raise LedgerError("founder authority requires the constitutional SOV denomination")
    fields = {"schema", "identity", "policy", "allocation_accounts"}
    if schema != SCHEMA:
        fields.add(reserve_mandates.FIELD)
    if schema in (founder_continuity.SCHEMA, founder_continuity.ATOMIC):
        fields.add(founder_continuity.CHARTER)
    if schema == founder_continuity.ATOMIC:
        fields.add("continuity_book")
    _object(entry, fields, "founder authority")
    actor = _identifier(entry["identity"], "founder authority identity")
    if actor == "governance" or any(actor in state[role] for role in ("accounts", "validators", "governors")):
        raise LedgerError("founder authority requires a distinct native identity")
    bindings = _object(entry["allocation_accounts"], {role for role, _ in ALLOCATION_BPS},
                       "constitutional allocation accounts")
    accounts = state["accounts"]
    names = {_identifier(account, "allocation account") for account in bindings.values()}
    expected = {bindings[role]: OPENING_ATOMS * bps // 10_000 for role, bps in ALLOCATION_BPS}
    funded = {account: record["balance"] for account, record in accounts.items() if record["balance"]}
    if len(names) != len(ALLOCATION_BPS) or funded != expected:
        raise LedgerError("founder authority requires the exact opening supply and allocation bindings")
    if names & ({genesis["native_fees"]["collector"]} | set(state["validator_payees"].values())):
        raise LedgerError("fee and payout accounts must be separate from opening allocations")
    ledger._policy(entry["policy"], state["retired_families"], expected_version=1, admitted=admitted)
    ledger._unique_genesis_keys(entry["policy"], seen_keys)
    state[FIELD] = {"identity": actor, "policy": deepcopy(entry["policy"]), "generation": 1, "nonce": 0,
                    "suspended": False, "vetoes": {}, "permits": {}, "revoked_keys": [], "former_holders": [],
                    "institutional_accounts": sorted(_initial_institutional_accounts(genesis))}
    if schema != SCHEMA:
        state[FIELD][reserve_mandates.FIELD] = reserve_mandates.configure(state, entry)
    if schema in (founder_continuity.SCHEMA, founder_continuity.ATOMIC):
        state[FIELD][founder_continuity.FIELD] = founder_continuity.configure(entry)


def _initial_institutional_accounts(genesis):
    bindings = genesis[FIELD]["allocation_accounts"]
    return {account for role, account in bindings.items() if role != "founder"} | {genesis["native_fees"]["collector"]}


def _is_commitment(value):
    return type(value) is str and COMMITMENT.fullmatch(value) is not None


def message(body):
    decision = body["payload"]["decision"]
    if decision in ROTATIONS:
        purpose = "authority-transition"
    elif decision in CONTINGENCY_DECISIONS | founder_continuity.DECISIONS:
        purpose = decision.replace("_", "-")
    elif decision == "enroll_institution":
        purpose = "institutional-enrollment"
    elif decision == ACTIVATE_SUCCESSOR:
        purpose = "operational-deployment"
    else:
        purpose = "institutional-decision"
    return DOMAIN + purpose.encode("ascii") + b"/v1\x00" + canonical(body)


def possession_message(body):
    decision = body["payload"]["decision"]
    if decision in founder_continuity.DECISIONS:
        purpose = ("continuity-possession-" + decision.replace("_", "-")).encode("ascii")
    else:
        purpose = b"institutional-custody-consent" if decision == "enroll_institution" else b"successor-possession"
    return DOMAIN + purpose + b"/v1\x00" + canonical(body)


def _successor_effect(action):
    effect = _object(action, SUCCESSOR_FIELDS | {"kind"}, "constitutional operational successor")
    if (effect["kind"] != SUCCESSOR or not _is_commitment(effect["predecessor"])
            or type(effect["release"]) is not str or not SOURCE.fullmatch(effect["release"])
            or any(type(effect[key]) is not str or not SHA256.fullmatch(effect[key])
                   for key in ("topology_sha256", "release_manifest_sha256"))):
        raise LedgerError("operational successor requires the exact deployment commitments")
    return effect


def _effect(body, *, reserve_profile=False, committee=None):
    kind, actor, payload = body["kind"], body["actor"], body["payload"]
    if kind in SPENDING:
        # The same economic payment keeps its veto across institutional source
        # accounts, envelope renewal, and transfer versus account provisioning.
        effect = {"category": "payment", "payee": payload.get("to", payload.get("account"))}
        # Standing mandate payments can vary in amount. A recipient veto must
        # also cover partial payments from an already authorized mandate.
        if not reserve_profile:
            effect["amount"] = payload.get("amount")
        return effect
    if kind in CUSTODY:
        return {"category": "custody", "kind": kind, "account": actor,
                "keys": payload.get("policy", {}).get("keys") if type(payload.get("policy")) is dict else None}
    # Changing a dossier, budget or topology pin does not lift a veto on
    # the same roster action. A permit still binds every exact body field.
    policy = (_object(payload.get("change"), label="founder-reviewed roster change").copy()
              if kind == SOV_DYNAMIC_ROSTER_OPERATION else payload.copy())
    if kind == SOV_DYNAMIC_ROSTER_OPERATION and policy.get("kind") == "stage_policy":
        policy.pop("effective_height", None)
        policy.pop("effective_epoch", None)
    if kind == SOV_DYNAMIC_ROSTER_OPERATION and committee is not None:
        from .validator_registry_governance import OPERATIONS, SCHEMA as MANAGED_REGISTRY

        operation = policy.get("kind")
        if committee["schema"] == MANAGED_REGISTRY and type(operation) is str and operation in OPERATIONS:
            # Certification refreshes the registry proof, while the veto follows the role.
            policy = {"kind": operation, "role": _identifier(policy.get("role"), "eligible validator role")}
    if type(policy.get("policy")) is dict:
        policy["policy"] = {key: value for key, value in policy["policy"].items() if key != "version"}
    policy.pop("parent", None)
    return {"category": "governance", "kind": kind, "payload": policy}


def _action(ledger, genesis, governance, authority, action):
    if type(action) is dict and action.get("kind") == SUCCESSOR:
        effect = _successor_effect(action)
        return effect, digest("founder-operational-successor-v1", effect)
    body = _object(action, _TX_FIELDS, "founder-reviewed native intent")
    if body["chain_id"] != ledger.chain_id or body["protocol"] != genesis["protocol"]:
        raise LedgerError("founder-reviewed intent belongs to a different chain or protocol")
    kind = _identifier(body["kind"], "reviewed transaction kind")
    actor = _identifier(body["actor"], "reviewed actor")
    _object(body["payload"], label="reviewed payload")
    if kind == SOV_DYNAMIC_ROSTER_OPERATION and not ledger.dynamic_sov_roster:
        raise LedgerError("the dynamic SOV roster profile is not enrolled")
    if not (kind in GOVERNED_ACTIONS and kind in governance and actor == "governance"
            or kind in SPENDING | CUSTODY and actor in authority["institutional_accounts"]):
        raise LedgerError("founder review requires a supported discretionary action")
    return (_effect(body, reserve_profile=reserve_mandates.FIELD in authority,
                    committee=genesis.get("validator_committee_handoff")),
            digest("founder-exact-native-intent-v1", body))


def _effect_id(effect):
    return digest("founder-institutional-effect-v1", effect)


def apply(ledger, state, genesis, governance, item, height):
    authority = state[FIELD]
    body = item["body"]
    if (body["actor"], body["nonce"], body["policy_version"]) != (
            authority["identity"], authority["nonce"], authority["generation"]):
        raise LedgerError("stale founder authority generation, nonce or holder")
    payload = _object(body["payload"], label="founder decision payload")
    decision = payload.get("decision")
    if type(decision) is not str:
        raise LedgerError("invalid founder decision")
    if ("panel_recovery" in genesis.get("continuity_test", {})
            or "opening_continuity" in genesis):
        from . import panel_recovery_test as panel
        if ("opening_continuity" in genesis and decision in panel.DECISIONS
                and decision != panel.REVIEW):
            raise LedgerError("opening review cannot replace governors")
        if decision in panel.DECISIONS:
            panel.apply(ledger, state, authority, item, height)
            authority["nonce"] += 1
            canonical(authority)
            return
    if (authority.get(founder_continuity.FIELD, {}).get("coverage_gap")
            and decision in {"authorize", "authorize_schedule", "enroll_institution", "resume", "withdraw_veto",
                             reserve_mandates.SET, ACTIVATE_SUCCESSOR, "amend_continuity"}):
        raise LedgerError("restore continuity coverage before discretionary authorization")
    if decision in founder_continuity.DECISIONS:
        if founder_continuity.FIELD not in authority:
            raise LedgerError("this chain has no enrolled continuity charter")
        def authorize_payment(permit):
            action = _object(permit["action"], _TX_FIELDS, "stewarded payment")
            if action["kind"] != "transfer":
                raise LedgerError("stewardship covers exact institutional transfers")
            _decide(ledger, genesis, governance, authority, {
                "decision": "authorize", "action": action, "evidence": permit["evidence"],
                "through_height": permit["through_height"],
            }, height)

        founder_continuity.apply(ledger, state, authority, item, height, message(body), possession_message(body),
                                 _install_successor, authorize_payment)
    elif founder_continuity.FIELD in authority and decision in CONTINGENCY_DECISIONS | {"succeed"}:
        raise LedgerError("succession requires an event-bound continuity designation")
    elif founder_continuity.restricted(authority):
        raise LedgerError("constitutional holder decisions require an active undisputed holder")
    elif decision == "amend_continuity" and genesis[FIELD]["schema"] == founder_continuity.ATOMIC:
        from .atomic_continuity import amend
        amend(ledger, state, authority, item, height)
    elif decision == "recover_contingency":
        _recover(ledger, state, authority, item, height)
    else:
        ledger._authorize(authority["policy"], item["signatures"], message(body), state["retired_families"],
                          exclude_retired=True)
        _apply_holder(ledger, state, genesis, governance, authority, item, payload, decision, height)
    authority["nonce"] += 1
    # Verify the authority's structural bounds before state-root computation.
    canonical(authority)


def _apply_holder(ledger, state, genesis, governance, authority, item, payload, decision, height):
    if (decision == "authorize" and "profile" in authority.get(founder_continuity.FIELD, {})
            and type(payload.get("action")) is dict and payload["action"].get("kind") in
            ("replace_governor", "replace_validator", "rotate_governor", "rotate_validator")):
        from .atomic_continuity import review_seat
        reviewed = review_seat(ledger, state, authority, item, height)
        _decide(ledger, genesis, governance, authority, reviewed, height)
    elif decision in ROTATIONS:
        _rotate(ledger, state, authority, item, decision)
    elif decision == "enroll_institution":
        _enroll(ledger, state, genesis, authority, item)
    elif decision == "designate_contingency":
        _designate(ledger, state, authority, item, height)
    elif decision == ACTIVATE_SUCCESSOR:
        _activate_successor(ledger, state, genesis, authority, item, height)
    else:
        if item["proof"] or item["approvals"]:
            raise LedgerError("founder control requires the separate founder credential")
        if decision == "cancel_contingency":
            _object(payload, {"decision", "designation"}, "founder contingency cancellation")
            _contingency(authority, payload)
            del authority["contingency"]
        elif decision in ("suspend", "resume"):
            _object(payload, {"decision"}, "founder suspension decision")
            authority["suspended"] = decision == "suspend"
            if authority["suspended"]:
                authority["permits"].clear()
        elif decision in (reserve_mandates.SET, reserve_mandates.REVOKE):
            reserve_mandates.decide(state, authority, genesis[FIELD], payload, height)
        elif decision == "authorize_schedule":
            _object(payload, {"decision", "entries"}, "founder payment schedule")
            entries = payload["entries"]
            if type(entries) is not list or not 1 <= len(entries) <= MAX_TRANSACTIONS:
                raise LedgerError("founder schedule exceeds the admitted authorization batch")
            for entry in entries:
                _object(entry, {"action", "evidence", "from_height", "through_height"}, "scheduled action")
                action = _object(entry["action"], _TX_FIELDS, "scheduled native intent")
                if type(action["kind"]) is not str or action["kind"] not in SPENDING:
                    raise LedgerError("standing schedules require exact institutional payments")
                _decide(ledger, genesis, governance, authority, {**entry, "decision": "authorize"}, height)
        else:
            _decide(ledger, genesis, governance, authority, payload, height)



def _decide(ledger, genesis, governance, authority, payload, height):
    decision = payload["decision"]
    permits, vetoes = authority["permits"], authority["vetoes"]
    if decision == "withdraw_veto":
        _object(payload, {"decision", "effect"}, "founder veto withdrawal")
        effect_id = payload["effect"]
        if not _is_commitment(effect_id) or effect_id not in vetoes:
            raise LedgerError("no matching active founder veto")
        del vetoes[effect_id]
        return
    if decision == "veto":
        _object(payload, {"decision", "action", "evidence"}, "founder veto")
    elif decision == "authorize":
        fields = {"decision", "action", "evidence", "through_height"}
        if "from_height" in payload:
            fields.add("from_height")
        _object(payload, fields, "founder authorization")
    else:
        raise LedgerError("unsupported founder decision")
    if not _is_commitment(payload["evidence"]):
        raise LedgerError("founder decision requires the disclosed evidence commitment")
    effect, exact = _action(ledger, genesis, governance, authority, payload["action"])
    effect_id = _effect_id(effect)
    if decision == "veto":
        vetoes[effect_id] = payload["evidence"]
        for key in tuple(key for key, row in permits.items() if row["effect"] == effect_id):
            del permits[key]
        return
    if authority["suspended"] or effect_id in vetoes:
        raise LedgerError("the founder veto or institutional suspension is active")
    action = payload["action"]
    if (action.get("kind") in SPENDING
            and action.get("actor") in authority.get(reserve_mandates.FIELD, {})):
        raise LedgerError("constitutional reserve payments use their signed reserve mandate")
    # An execution can consume only authority certified in a previous block.
    first_execution = height + 1
    start = _integer(payload.get("from_height", first_execution), first_execution, label="founder schedule start")
    expires = _integer(payload["through_height"], start, label="founder authorization expiry")
    if action.get("kind") != SUCCESSOR and expires > _integer(action["valid_until"], height, label="action expiry"):
        raise LedgerError("founder approval cannot outlive the exact intent")
    for expired in tuple(key for key, row in permits.items() if row["through_height"] < height):
        del permits[expired]

    permits[exact] = {"effect": effect_id, "from_height": start, "through_height": expires,
                      "evidence": payload["evidence"]}


def operational_deployment(state):
    return state.get(FIELD, {}).get(DEPLOYMENT)


def _deployment_predecessor(authority, chain_id, proposed):
    current = authority.get(DEPLOYMENT)
    predecessor = chain_id if current is None else current["id"]
    if proposed != predecessor:
        raise LedgerError("operational deployment does not extend the current certified predecessor")


def _activate_successor(ledger, state, genesis, authority, item, height):
    body = item["body"]
    payload = _object(body["payload"], {"decision", "parent", "action"}, "operational activation")
    if reserve_mandates.FIELD not in authority:
        raise LedgerError("operational deployment requires the constitutional reserve profile")
    if "native_compute" in genesis:
        raise LedgerError("operational deployment requires separate application upgrade admission")
    if item["proof"] or payload["parent"] != ledger.tip:
        raise LedgerError("operational deployment requires the exact current certified parent")
    action = _successor_effect(payload["action"])
    _deployment_predecessor(authority, ledger.chain_id, action["predecessor"])
    exact = digest("founder-operational-successor-v1", action)
    _require(authority, action, exact, height)
    ledger._quorum(state, item["approvals"], message(body), retirement=state["retired_families"], governance=True)
    deployment = {**{key: action[key] for key in SUCCESSOR_FIELDS}, "height": height}
    commitment = digest("sovereign-certified-operational-deployment-v1", {
        "chain_id": ledger.chain_id, "parent": ledger.tip, **deployment,
    })
    authority[DEPLOYMENT] = {**deployment, "id": commitment}
    del authority["permits"][exact]


def _enroll(ledger, state, genesis, authority, item):
    payload = _object(item["body"]["payload"], {"decision", "account", "evidence"},
                      "institutional account enrollment")
    name = _identifier(payload["account"], "institutional custody account")
    record = state["accounts"].get(name)
    if (authority["suspended"] or not _is_commitment(payload["evidence"]) or record is None
            or name in authority["institutional_accounts"] or name == genesis[FIELD]["allocation_accounts"]["founder"]
            or name in state["validator_payees"].values() or record["nonce"] or record["balance"]):
        raise LedgerError("institutional enrollment requires an unused empty consented account and current authority")
    ledger._quorum(state, item["approvals"], message(item["body"]), governance=True)
    ledger._authorize(record["policy"], item["proof"], possession_message(item["body"]), state["retired_families"],
                      all_keys=True)
    authority["institutional_accounts"] = sorted([*authority["institutional_accounts"], name])


def _rotate(ledger, state, authority, item, decision):
    payload = _object(item["body"]["payload"], {"decision", "identity", "policy", "evidence"},
                      "constitutional authority transition")
    if not _is_commitment(payload["evidence"]):
        raise LedgerError("authority transition requires independent evidence")
    identity = _identifier(payload["identity"], "successor identity")
    same_holder = identity == authority["identity"]
    if decision == "rotate" and (not same_holder or item["approvals"]):
        raise LedgerError("key replacement must preserve the holder")
    if decision == "succeed":
        if same_holder:
            raise LedgerError("succession requires a distinct eligible incoming holder")
        ledger._quorum(state, item["approvals"], message(item["body"]), governance=True)
    new_policy = payload["policy"]
    _validate_next_policy(ledger, state, authority, identity, new_policy)
    ledger._authorize(new_policy, item["proof"], possession_message(item["body"]), state["retired_families"],
                      all_keys=True)
    _install_successor(authority, identity, new_policy)


def _validate_next_policy(ledger, state, authority, identity, policy):
    if identity != authority["identity"]:
        occupied = {"governance", *authority["former_holders"]}
        for role in ("accounts", "validators", "governors", "retired_validators", "retired_governors"):
            occupied.update(state.get(role, ()))
        if identity in occupied:
            raise LedgerError("succession requires a distinct eligible incoming holder")
    ledger._policy(policy, state["retired_families"], expected_version=authority["policy"]["version"] + 1,
                   admitted=ledger._admitted_algorithms(state))
    if policy["threshold"] < authority["policy"]["threshold"]:
        raise LedgerError("constitutional threshold cannot be reduced")
    ledger._ensure_distinct_keys(state, policy)


def _designate(ledger, state, authority, item, height):
    body = item["body"]
    payload = _object(body["payload"], {"decision", "identity", "policy", "witness_policy", "evidence",
                                        "not_before", "through_height"}, "founder contingency designation")
    if "contingency" in authority:
        raise LedgerError("cancel the existing founder contingency before designating another")
    if not _is_commitment(payload["evidence"]):
        raise LedgerError("founder contingency requires independent designation evidence")
    first_height = _integer(payload["not_before"], height + 1, label="founder contingency activation height")
    _integer(payload["through_height"], first_height, label="founder contingency expiration height")
    identity = _identifier(payload["identity"], "designated authority identity")
    policy, witness = payload["policy"], payload["witness_policy"]
    _validate_next_policy(ledger, state, authority, identity, policy)
    retired = state["retired_families"]
    ledger._policy(witness, retired, expected_version=1, admitted=ledger._admitted_algorithms(state))
    ledger._ensure_distinct_keys(state, witness)
    if set(policy["keys"].values()) & set(witness["keys"].values()):
        raise LedgerError("founder contingency witness and recipient require distinct keys")
    ledger._authorize(policy, item["proof"], possession_message(body), retired, all_keys=True)
    ledger._quorum(state, item["approvals"], message(body), governance=True)
    authority["contingency"] = {**deepcopy(payload), "id": digest("founder-contingency-v1", body)}


def _contingency(authority, payload):
    plan = authority.get("contingency")
    if plan is None or payload["designation"] != plan["id"]:
        raise LedgerError("no matching certified founder contingency")
    return plan


def _recover(ledger, state, authority, item, height):
    body = item["body"]
    payload = _object(body["payload"], {"decision", "designation", "evidence"}, "founder contingency recovery")
    plan = _contingency(authority, payload)
    if not plan["not_before"] <= height <= plan["through_height"]:
        raise LedgerError("founder contingency is outside its certified activation window")
    if not _is_commitment(payload["evidence"]):
        raise LedgerError("founder contingency recovery requires independent event evidence")
    retired = state["retired_families"]
    ledger._authorize(plan["witness_policy"], item["signatures"], message(body), retired, exclude_retired=True)
    ledger._authorize(plan["policy"], item["proof"], possession_message(body), retired, all_keys=True)
    ledger._quorum(state, item["approvals"], message(body), governance=True)
    _install_successor(authority, plan["identity"], plan["policy"])


def _install_successor(authority, identity, policy):
    retired = {digest("former-founder-key-v1", key) for key in authority["policy"]["keys"].values()}
    authority["revoked_keys"] = sorted(retired.union(authority["revoked_keys"]))
    same_holder = identity == authority["identity"]
    if not same_holder:
        authority["former_holders"].append(authority["identity"])
    authority.update(identity=identity, policy=deepcopy(policy), generation=authority["generation"] + 1)
    authority["permits"].clear()
    authority.pop("contingency", None)
    founder_continuity.after_install(authority, same_holder=same_holder)


def protect_role_keys(state, proposed):
    authority = state[FIELD]
    protected = set(authority["policy"]["keys"].values())
    if "contingency" in authority:
        plan = authority["contingency"]
        protected.update(plan["policy"]["keys"].values())
        protected.update(plan["witness_policy"]["keys"].values())
    for policy in founder_continuity.policies(authority):
        protected.update(policy["keys"].values())
    if (proposed & protected
            or {digest("former-founder-key-v1", key) for key in proposed}.intersection(authority["revoked_keys"])):
        raise LedgerError("key is reserved for constitutional founder authority")


def protects_identity(state, name):
    authority = state.get(FIELD)
    if authority is None:
        return False
    if name in (authority["identity"], *authority["former_holders"]):
        return True
    if "contingency" in authority and name == authority["contingency"]["identity"]:
        return True
    return any(name == plan["identity"]
               for plan in authority.get(founder_continuity.FIELD, {}).get("designations", {}).values())


def _require(authority, effect, exact, height):
    effect_id = _effect_id(effect)
    if authority["suspended"] or effect_id in authority["vetoes"]:
        raise LedgerError("the founder veto or institutional suspension is active")
    c = authority.get(founder_continuity.FIELD, {})
    if "legal_expiry" in c and c["coverage_gap"] and effect.get("category") != "payment":
        raise LedgerError("restore continuity coverage before discretionary execution")
    if founder_continuity.restricted(authority) and effect.get("category") != "payment":
        raise LedgerError("continuity hold preserves payments and withholds discretionary authority")
    permit = authority["permits"].get(exact)
    if permit is None or permit["effect"] != effect_id or not permit["from_height"] <= height <= permit["through_height"]:
        raise LedgerError("the exact action requires an effective certified founder approval")
    if "stewardship" in permit and authority[founder_continuity.FIELD]["dispute"] is not None:
        raise LedgerError("disputed continuity withholds stewarded payment permits")


def consume(ledger, state, item, height, *, governed, institutional):
    body = item["body"]
    kind, actor = body["kind"], body["actor"]
    if kind == KIND or not (governed or actor in institutional):
        return False
    if governed and kind not in GOVERNED_ACTIONS:
        raise LedgerError("governance action has no enrolled constitutional authorization path")
    if not governed and kind not in SPENDING | CUSTODY:
        raise LedgerError("institutional account action has no founder-controlled execution path")
    authority = state[FIELD]
    effect = _effect(body, reserve_profile=reserve_mandates.FIELD in authority,
                     committee=state.get("validator_committee_handoff"))
    mandate = authority.get(reserve_mandates.FIELD, {}).get(actor)
    if mandate is not None and kind in SPENDING:
        if authority["suspended"] or _effect_id(effect) in authority["vetoes"]:
            raise LedgerError("the founder veto or institutional suspension is active")
        ledger._quorum(state, item["approvals"], tx_message(body), governance=True)
        reserve_mandates.charge(mandate, body, height)
        return True
    exact = digest("founder-exact-native-intent-v1", body)
    _require(authority, effect, exact, height)
    if not governed:
        ledger._quorum(state, item["approvals"], tx_message(body), governance=True)
    del authority["permits"][exact]
    return not governed


def verify_operational_successor(state, statement):
    """Check the latest witnessed certified authority before release preflight."""
    action = _successor_effect({"kind": SUCCESSOR, **{key: statement[key] for key in SUCCESSOR_FIELDS}})
    exact = digest("founder-operational-successor-v1", action)
    authority = state[FIELD]
    height = statement["checkpoint"]["height"]
    if reserve_mandates.FIELD in authority:
        _deployment_predecessor(authority, statement["chain_id"], action["predecessor"])
        height += 1
    _require(authority, action, exact, height)
