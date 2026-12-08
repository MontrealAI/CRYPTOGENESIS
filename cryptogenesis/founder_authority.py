"""Genesis-enrolled founder authority enforced by the certified ledger."""

from copy import deepcopy
import re

from .codec import canonical, digest
from .ledger import MAX_TRANSACTIONS, LedgerError, _TX_FIELDS, _identifier, _integer, _object, tx_message
from .sov_constitution import ALLOCATION_BPS, DECIMALS, OPENING_ATOMS

FIELD = "founder_authority"
SCHEMA = "sovereign.founder-authority.v1"
KIND = "founder_decision"
SUCCESSOR = "operational_successor"
CUSTODY = frozenset({"rotate", "recover", "set_recovery", "clear_recovery"})
SPENDING = frozenset({"transfer", "sponsor_account"})
# A new ledger governance kind must be explicitly enrolled here before it
# can receive a Founder permit or execute under this constitution.
GOVERNED_ACTIONS = frozenset({
    "retire_family", "rotate_validator", "replace_validator",
    "rotate_governor", "replace_governor", "set_validator_payee",
})
SUCCESSOR_FIELDS = frozenset({"predecessor", "release", "topology_sha256", "release_manifest_sha256"})
COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
SHA256 = re.compile(r"[0-9a-f]{64}")
SOURCE = re.compile(r"[0-9a-f]{40}")
DOMAIN = b"SOVEREIGN/constitutional-founder/"
ROTATIONS = frozenset({"rotate", "succeed"})


def configure(ledger, genesis, state, seen_keys, admitted):
    entry = _object(genesis[FIELD], {"schema", "identity", "policy", "allocation_accounts"}, "founder authority")
    if entry["schema"] != SCHEMA or genesis.get("native_asset") != {"symbol": "SOV", "decimals": DECIMALS}:
        raise LedgerError("founder authority requires the constitutional SOV denomination")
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


def _initial_institutional_accounts(genesis):
    bindings = genesis[FIELD]["allocation_accounts"]
    return {account for role, account in bindings.items() if role != "founder"} | {genesis["native_fees"]["collector"]}


def _is_commitment(value):
    return type(value) is str and COMMITMENT.fullmatch(value) is not None


def message(body):
    decision = body["payload"]["decision"]
    if decision in ROTATIONS:
        purpose = "authority-transition"
    elif decision == "enroll_institution":
        purpose = "institutional-enrollment"
    else:
        purpose = "institutional-decision"
    return DOMAIN + purpose.encode("ascii") + b"/v1\x00" + canonical(body)


def possession_message(body):
    purpose = b"institutional-custody-consent" if body["payload"]["decision"] == "enroll_institution" else b"successor-possession"
    return DOMAIN + purpose + b"/v1\x00" + canonical(body)


def _successor_effect(action):
    effect = _object(action, SUCCESSOR_FIELDS | {"kind"}, "constitutional operational successor")
    if (effect["kind"] != SUCCESSOR or not _is_commitment(effect["predecessor"])
            or type(effect["release"]) is not str or not SOURCE.fullmatch(effect["release"])
            or any(type(effect[key]) is not str or not SHA256.fullmatch(effect[key])
                   for key in ("topology_sha256", "release_manifest_sha256"))):
        raise LedgerError("operational successor requires the exact deployment commitments")
    return effect


def _effect(body):
    kind, actor, payload = body["kind"], body["actor"], body["payload"]
    if kind in SPENDING:
        # The same economic payment keeps its veto across institutional source
        # accounts, envelope renewal, and transfer versus account provisioning.
        return {"category": "payment", "payee": payload.get("to", payload.get("account")),
                "amount": payload.get("amount")}
    if kind in CUSTODY:
        return {"category": "custody", "kind": kind, "account": actor,
                "keys": payload.get("policy", {}).get("keys") if type(payload.get("policy")) is dict else None}
    policy = payload.copy()
    if type(policy.get("policy")) is dict:
        policy["policy"] = {key: value for key, value in policy["policy"].items() if key != "version"}
    policy.pop("parent", None)
    return {"category": "governance", "kind": kind, "payload": policy}


def _action(ledger, genesis, governance, institutional, action):
    if type(action) is dict and action.get("kind") == SUCCESSOR:
        effect = _successor_effect(action)
        return effect, digest("founder-operational-successor-v1", effect)
    body = _object(action, _TX_FIELDS, "founder-reviewed native intent")
    if body["chain_id"] != ledger.chain_id or body["protocol"] != genesis["protocol"]:
        raise LedgerError("founder-reviewed intent belongs to a different chain or protocol")
    kind = _identifier(body["kind"], "reviewed transaction kind")
    actor = _identifier(body["actor"], "reviewed actor")
    _object(body["payload"], label="reviewed payload")
    if not (kind in GOVERNED_ACTIONS and kind in governance and actor == "governance"
            or kind in SPENDING | CUSTODY and actor in institutional):
        raise LedgerError("founder review requires a supported discretionary action")
    return _effect(body), digest("founder-exact-native-intent-v1", body)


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
    ledger._authorize(authority["policy"], item["signatures"], message(body), state["retired_families"],
                      exclude_retired=True)
    if decision in ROTATIONS:
        _rotate(ledger, state, authority, item, decision)
    elif decision == "enroll_institution":
        _enroll(ledger, state, genesis, authority, item)
    else:
        if item["proof"] or item["approvals"]:
            raise LedgerError("founder control requires the separate founder credential")
        if decision in ("suspend", "resume"):
            _object(payload, {"decision"}, "founder suspension decision")
            authority["suspended"] = decision == "suspend"
            if authority["suspended"]:
                authority["permits"].clear()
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
                _decide(ledger, genesis, governance, authority, {**entry, "decision": "authorize"}, height,
                        from_height=entry["from_height"])
        else:
            _decide(ledger, genesis, governance, authority, payload, height)
    authority["nonce"] += 1
    # The signed wire and authenticated state share the same structural bounds.
    # Verify this slice before any state-root computation or certification.
    canonical(authority)


def _decide(ledger, genesis, governance, authority, payload, height, *, from_height=None):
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
    effect, exact = _action(ledger, genesis, governance, authority["institutional_accounts"], payload["action"])
    effect_id = _effect_id(effect)
    if decision == "veto":
        vetoes[effect_id] = payload["evidence"]
        for key in tuple(key for key, row in permits.items() if row["effect"] == effect_id):
            del permits[key]
        return
    if authority["suspended"] or effect_id in vetoes:
        raise LedgerError("the founder veto or institutional suspension is active")
    # An execution can consume only authority certified in a previous block.
    first_execution = height + 1
    start = (_integer(from_height, first_execution, label="founder schedule start")
             if "from_height" in payload else first_execution)
    expires = _integer(payload["through_height"], start, label="founder authorization expiry")
    action = payload["action"]
    if action.get("kind") != SUCCESSOR and expires > _integer(action["valid_until"], height, label="action expiry"):
        raise LedgerError("founder approval cannot outlive the exact intent")
    for expired in tuple(key for key, row in permits.items() if row["through_height"] < height):
        del permits[expired]

    permits[exact] = {"effect": effect_id, "from_height": start, "through_height": expires,
                      "evidence": payload["evidence"]}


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
    identity = _identifier(payload["identity"], "successor identity")
    if not _is_commitment(payload["evidence"]):
        raise LedgerError("authority transition requires independent evidence")
    if decision == "rotate":
        if identity != authority["identity"] or item["approvals"]:
            raise LedgerError("key replacement must preserve the holder")
    else:
        occupied = {authority["identity"], "governance", *authority["former_holders"]}
        for role in ("accounts", "validators", "governors", "retired_validators", "retired_governors"):
            occupied.update(state.get(role, ()))
        if identity in occupied:
            raise LedgerError("succession requires a distinct eligible incoming holder")
        ledger._quorum(state, item["approvals"], message(item["body"]), governance=True)
    new_policy = payload["policy"]
    ledger._policy(new_policy, state["retired_families"], expected_version=authority["policy"]["version"] + 1,
                   admitted=ledger._admitted_algorithms(state))
    if new_policy["threshold"] < authority["policy"]["threshold"]:
        raise LedgerError("constitutional threshold cannot be reduced")
    ledger._ensure_distinct_keys(state, new_policy)
    ledger._authorize(new_policy, item["proof"], possession_message(item["body"]), state["retired_families"],
                      all_keys=True)
    retired = {digest("former-founder-key-v1", key) for key in authority["policy"]["keys"].values()}
    authority["revoked_keys"] = sorted(retired.union(authority["revoked_keys"]))
    if decision == "succeed":
        authority["former_holders"].append(authority["identity"])
    authority.update(identity=identity, policy=deepcopy(new_policy), generation=authority["generation"] + 1)
    authority["permits"].clear()


def protect_role_keys(state, proposed):
    authority = state[FIELD]
    if (proposed & set(authority["policy"]["keys"].values())
            or {digest("former-founder-key-v1", key) for key in proposed}.intersection(authority["revoked_keys"])):
        raise LedgerError("key is reserved for constitutional founder authority")


def protects_identity(state, name):
    authority = state.get(FIELD)
    return authority is not None and name in (authority["identity"], *authority["former_holders"])


def _require(authority, effect, exact, height):
    effect_id = _effect_id(effect)
    if authority["suspended"] or effect_id in authority["vetoes"]:
        raise LedgerError("the founder veto or institutional suspension is active")
    permit = authority["permits"].get(exact)
    if permit is None or permit["effect"] != effect_id or not permit["from_height"] <= height <= permit["through_height"]:
        raise LedgerError("the exact action requires an effective certified founder approval")


def consume(ledger, state, item, height, *, governed, institutional):
    body = item["body"]
    kind, actor = body["kind"], body["actor"]
    if kind == KIND or not (governed or actor in institutional):
        return False
    if governed and kind not in GOVERNED_ACTIONS:
        raise LedgerError("governance action has no enrolled constitutional authorization path")
    if not governed and kind not in SPENDING | CUSTODY:
        raise LedgerError("institutional account action has no founder-controlled execution path")
    effect = _effect(body)
    exact = digest("founder-exact-native-intent-v1", body)
    authority = state[FIELD]
    _require(authority, effect, exact, height)
    if not governed:
        ledger._quorum(state, item["approvals"], tx_message(body), governance=True)
    del authority["permits"][exact]
    return not governed


def verify_operational_successor(state, statement):
    """Check the latest witnessed certified authority before release preflight."""
    action = _successor_effect({"kind": SUCCESSOR, **{key: statement[key] for key in SUCCESSOR_FIELDS}})
    exact = digest("founder-operational-successor-v1", action)
    _require(state[FIELD], action, exact, statement["checkpoint"]["height"])
