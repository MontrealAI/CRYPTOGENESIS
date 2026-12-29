"""Opt-in experimental TEST domain with no predecessor and no financial authority."""
import hashlib
from copy import deepcopy
from pathlib import Path
import re

from cryptogenesis import evolution_registry as registry, evolution_constitution, reserve_mandates
from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import (LedgerError, _object, _identifier, _GOVERNANCE,
                                  FOUNDER_DECISION, make_genesis, PQ_ONLY_LAUNCH_PROFILE,
                                  SUSTAINED_ROUND_PROFILE, tx_message)
from cryptogenesis.sov_constitution import ALLOCATION_BPS, OPENING_ATOMS
from . import mandate, program, prepare

SCHEMA = "sovereign.constitutional-test.fresh.v1"
NAME = "SOVEREIGN-v888-CONSTITUTIONAL-TEST-X-"
KIND = "test_mandate_action"
NODES = ("node1", "node2", "node3", "node4")
WITNESSES = ("watch1", "watch2", "watch3")
HOLDER = "founding-holder"
PAYEES = {name: "pay-" + name for name in NODES}
FEES = {"collector": "fees", "transfer": 9, "registration": 14}
ECONOMICS = {"payees": PAYEES, "share_bps": 3333}
ACCOUNTS = tuple(k for k, _ in ALLOCATION_BPS) + tuple(PAYEES.values()) + ("fees", "visitor", "builder")
TEST_ROLES = ACCOUNTS + (HOLDER,) + tuple("review-" + k for k in sorted(registry.BASE))
DOMAIN = b"SOVEREIGN/v888/isolated-test-mandate/1\x00"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build_pin():
    files = ("__init__.py", "prepare.py", "profile.py", "program.py", "mandate.py", "osaka.py",
             "custody.py", "node.py", "peer.py")
    root = Path(__file__).resolve().parent
    return sha(canonical({"base": prepare.WHEEL, "modules": {
        name: sha((root / name).read_bytes()) for name in files}}))


def selected(genesis):
    value = genesis.get("constitutional_test")
    return type(value) is dict and value.get("schema") == SCHEMA


def held():
    return {role: {"purpose": digest("reserved-no-disbursement-test", role), "recipients": [],
                   "total_atoms": 0, "per_payment_atoms": 0, "from_height": 1,
                   "through_height": 1} for role in reserve_mandates.ROLES}


def baseline():
    from . import osaka
    pin = build_pin()
    rows = {role: registry.descriptor(impl, "d7fff46df42c710583a2a89cd70e12de75cf0b7a",
             digest("base-wheel", prepare.WHEEL), digest("base-spec", [role, impl]),
             digest("test-profile-binding", pin)) for role, impl in registry.BASE.items()}
    rows["evm"] = osaka.descriptor()
    return rows


def construct(network, policies, authority, *, opening=1):
    """Pure construction from fresh public policies. No operational enrollment."""
    _object(policies, set(TEST_ROLES + NODES + WITNESSES), "separate TEST policies")
    balances = {role: OPENING_ATOMS * bps // 10000 for role, bps in ALLOCATION_BPS}
    accounts = {k: {"policy": policies[k], "balance": balances.get(k, 0)} for k in ACCOUNTS}
    config = mandate.instrument(network, build_pin(), authority, opening=opening, reviewers=["verification"])
    return make_genesis(accounts, {k: policies[k] for k in NODES}, network,
        governors={}, pq_only=True, native_rounds=True, sustained_rounds=True,
        validator_replacement=True, validator_economics=ECONOMICS,
        native_asset={"symbol": "TEST", "decimals": 9}, native_fees=FEES,
        founder_authority={"identity": HOLDER, "schema": reserve_mandates.SCHEMA,
                           "policy": policies[HOLDER], "allocation_accounts": {k: k for k in balances},
                           "reserve_mandates": held()},
        native_compute=program.compute_config(),
        evolution_registry={"active": baseline(), "constitution": evolution_constitution.pin(),
                            "reviewers": {k: policies["review-" + k] for k in registry.BASE}},
        constitutional_test={"schema": SCHEMA, "scope": "isolated-experimental-test", "mandate": config,
                             "witnesses": {k: policies[k] for k in WITNESSES}})


def check(g):
    from cryptogenesis.constitutional_test import FIELDS
    _object(g, FIELDS | {"native_compute", "evolution_registry"}, "fresh TEST")
    entry = _object(g["constitutional_test"], {"schema", "scope", "mandate", "witnesses"})
    cfg = mandate.initial(entry["mandate"])["instrument"]
    _object(entry["witnesses"], set(WITNESSES))
    fa = _object(g["founder_authority"])
    registry_config = _object(g["evolution_registry"], {"active", "constitution", "reviewers"})
    if not (selected(g) and entry["scope"] == "isolated-experimental-test"
            and re.fullmatch(NAME + r"[0-9a-f]{32}", cfg["network"])
            and cfg["network"] != NAME + "0" * 32 and cfg["network"] == g["name"]
            and cfg["build"] == build_pin() and cfg["reviewers"] == ["verification"]
            and g["launch_profile"] == PQ_ONLY_LAUNCH_PROFILE and g["round_protocol"] == SUSTAINED_ROUND_PROFILE
            and g["native_asset"] == {"symbol": "TEST", "decimals": 9}
            and g["native_compute"] == program.compute_config() and registry_config["active"] == baseline()
            and g["governors"] == {} and set(g["validators"]) == set(NODES)
            and set(g["accounts"]) == set(ACCOUNTS) and g["validator_economics"] == ECONOMICS
            and g["native_fees"] == FEES and fa.get("schema") == reserve_mandates.SCHEMA
            and fa.get("identity") == HOLDER and fa.get("reserve_mandates") == held()
            and fa.get("allocation_accounts") == {k: k for k, _ in ALLOCATION_BPS}):
        raise LedgerError("invalid independent TEST instrument")


def initialize(ledger, g, state, seen_keys, admitted):
    for policy in g["constitutional_test"]["witnesses"].values():
        ledger._policy(policy, state["retired_families"], expected_version=1, admitted=admitted)
        ledger._unique_genesis_keys(policy, seen_keys)
    state["founding"] = mandate.initial(g["constitutional_test"]["mandate"])


def body_for(ledger, decision, policy=None):
    st = ledger.state["founding"]
    return {"protocol": 1, "kind": KIND, "actor": "governance", "chain_id": ledger.chain_id,
            "valid_until": ledger.height + 1, "nonce": st["sequence"], "policy_version": st["epoch"],
            "payload": {"parent": ledger.tip, "action": decision, "policy": policy}}


def message(body, role, identity):
    return DOMAIN + canonical([role, identity]) + b"\x00" + tx_message(body)


def handle(ledger, state, item, height):
    """Accept only chain-bound, single-height, role-specific native decisions."""
    body = item["body"]
    kind = body["kind"]
    if type(kind) is not str:
        raise LedgerError("invalid action")
    active = state["founding"]
    if kind != KIND:
        # Neither handoff nor expiry admits the wheel's older policy surface.
        # All institutional decisions in this experiment use the scoped action
        # below. Ordinary owners still use their own native account policies.
        if kind == FOUNDER_DECISION:
            raise LedgerError("legacy holder decisions are outside this TEST profile")
        if kind in _GOVERNANCE or body["actor"] in state["founder_authority"]["institutional_accounts"]:
            raise LedgerError("legacy institutional powers are outside this TEST profile")
        return False
    args = _object(body["payload"], {"action", "policy", "parent"})
    action = _object(args["action"])
    policy = args["policy"]
    if canonical(body) != canonical(body_for(ledger, action, policy)):
        raise LedgerError("stale TEST mandate body")
    proof = _object(item["proof"], {"review", "consent"})
    approvers = _object(item["approvals"])
    founder = _object(item["signatures"])
    reviews, accepts = _object(proof["review"]), _object(proof["consent"])
    authority = state["founder_authority"]
    if authority["suspended"] or authority["identity"] != HOLDER:
        raise LedgerError("authority needs separate reassessment")
    roster = deepcopy(state["governors"])
    if action.get("kind") == "appoint":
        seat = _identifier(action.get("seat"))
        if (seat in roster or seat in state["accounts"] or seat in state["validators"] or
                seat in state["retired_validators"] or seat in state["retired_governors"] or
                seat in TEST_ROLES + WITNESSES or seat in registry.BASE or seat == "governance"):
            raise LedgerError("non-distinct appointment")
        ledger._policy(policy, state["retired_families"], expected_version=1,
                       admitted=ledger._admitted_algorithms(state))
        ledger._ensure_distinct_keys(state, policy)
        roster[seat] = deepcopy(policy)
    elif policy is not None:
        raise LedgerError("unexpected policy")
    def verify(role, signatures, members):
        for member, sig in signatures.items():
            if member not in members:
                raise LedgerError("ineligible signer")
            ledger._authorize(members[member], sig, message(body, role, member),
                              state["retired_families"], all_keys=True)
    if founder:
        verify("holder", {HOLDER: founder}, {HOLDER: authority["policy"]})
    verify("review", reviews, ledger.genesis["evolution_registry"]["reviewers"])
    verify("consent", accepts, roster)
    verify("seat", approvers, roster)
    outcome = mandate.apply(active, action, height=height, founder=bool(founder),
                            reviewers=list(reviews), consents=list(accepts), seats=list(approvers))
    if set(roster) != set(outcome["roster"]):
        raise LedgerError("appointment and mandate differ")
    state["governors"] = roster
    state["founding"] = outcome
    if active["epoch"] != outcome["epoch"] or active["mode"] != outcome["mode"]:
        state["epoch"] += 1
        authority["permits"] = {}
    return True
