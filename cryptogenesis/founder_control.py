"""Constitutional decisions and institutional disbursements on the native TEST ledger."""

from copy import deepcopy

from .codec import digest

FIELD = "founder_control"
PROFILE = "sovereign.founder-control-test.v1"
PROPOSE = "founder_propose"
DECIDE = "founder_decide"
DISBURSE = "institutional_disbursement"
RENEW = "renew_founder_keys"
ACCOUNT_INTENTS = frozenset({PROPOSE, DECIDE})
GOVERNANCE_INTENTS = frozenset({DISBURSE, RENEW})
CATEGORIES = {
    DISBURSE: "institutional-finance",
    RENEW: "constitutional-credentials",
    "rotate_governor": "institutional-governance",
    "replace_governor": "institutional-governance",
    "rotate_validator": "validator-operations",
    "replace_validator": "validator-operations",
    "set_validator_payee": "validator-economics",
}
ORDINARY = frozenset({"transfer", "sponsor_account", "rotate", "recover", "set_recovery", "clear_recovery"})
# This TEST profile keeps review packets in bounded native state. The reviewed
# production architecture will need separately paged decision and veto storage.
MAX_TEST_PROPOSALS = 128
MAX_REVIEW_BLOCKS = 10_000


def configure(genesis, state):
    from .ledger import LedgerError, SUSTAINED_ROUND_PROFILE, _identifier, _integer, _object
    from .sov_constitution import ALLOCATION_BPS, DECIMALS, OPENING_ATOMS

    supported = {"protocol", "name", "accounts", "validators", "retirement_rule", "launch_profile",
                 "validator_membership", "round_protocol", "native_asset", "native_fees", "governors",
                 "validator_economics", "native_batch", FIELD}
    config = _object(genesis[FIELD], {"profile", "authority", "proposer", "allocations", "spending_caps"},
                     "founder control configuration")
    if (config["profile"] != PROFILE or genesis.get("native_asset") != {"symbol": "TEST", "decimals": DECIMALS}
            or genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE or "validator_economics" not in genesis
            or set(genesis) - supported):
        raise LedgerError("founder control requires its explicit sustained valueless profile")
    roles = dict(ALLOCATION_BPS)
    allocations = _object(config["allocations"], set(roles), "constitutional allocations")
    caps = _object(config["spending_caps"], set(roles) - {"founder"}, "institutional spending caps")
    names = {_identifier(name, "allocation account") for name in allocations.values()}
    authority = _identifier(config["authority"], "founder authority account")
    proposer = _identifier(config["proposer"], "institutional proposer account")
    fee_roles = {genesis["native_fees"]["collector"], *state["validator_payees"].values()}
    if (len(names) != len(roles) or authority == proposer or {authority, proposer} & names
            or (names | {authority, proposer}) & fee_roles
            or not (names | {authority, proposer}).issubset(state["accounts"])):
        raise LedgerError("allocations, constitutional authority, proposer and fee roles must be distinct")
    expected = {allocations[role]: OPENING_ATOMS * bps // 10_000 for role, bps in roles.items()}
    if {name: row["balance"] for name, row in state["accounts"].items() if row["balance"]} != expected:
        raise LedgerError("founder control requires the exact five opening balances")
    for role, cap in caps.items():
        _integer(cap, 0, expected[allocations[role]], "institutional spending cap")
    state[FIELD] = {"decisions": {}, "spent": dict.fromkeys(caps, 0), "retired_authority_keys": []}


def protected(config):
    return {config["authority"], *(name for role, name in config["allocations"].items() if role != "founder")}


def before(genesis, body):
    from .ledger import LedgerError, _identifier

    config = genesis[FIELD]
    kind, actor, payload = body["kind"], body["actor"], body["payload"]
    if kind in ACCOUNT_INTENTS:
        expected = config["proposer"] if kind == PROPOSE else config["authority"]
        if actor != expected:
            raise LedgerError("the enrolled institutional proposer or founder authority is required")
        return
    if actor in protected(config) or actor == config["proposer"]:
        raise LedgerError("protected institutional and authority accounts cannot originate ordinary transactions")
    if kind in ORDINARY:
        if "fee_sponsor" in payload and type(payload["fee_sponsor"]) is dict:
            payer = _identifier(payload["fee_sponsor"].get("account"), "fee sponsor")
            if payer in protected(config) or payer == config["proposer"]:
                raise LedgerError("protected accounts cannot sponsor fees")
        return
    if kind not in CATEGORIES:
        raise LedgerError("institutional intent has no category in the founder control profile")


def balance_snapshot(genesis, state):
    config = genesis[FIELD]
    return {name: state["accounts"][name]["balance"] for name in protected(config) | {config["proposer"]}}


def after(genesis, state, body, balances):
    from .ledger import LedgerError

    config = genesis[FIELD]
    spender, amount = None, 0
    if body["kind"] == DISBURSE:
        spender = config["allocations"][body["payload"]["institution"]]
        amount = body["payload"]["amount"]
    for name, opening in balances.items():
        closing = state["accounts"][name]["balance"]
        if ((name == spender and closing != opening - amount)
                or (name != spender and closing < opening)
                or (name in (config["authority"], config["proposer"]) and closing != 0)):
            raise LedgerError("unauthorized protected account balance movement")


def _generation(genesis, state):
    return state["accounts"][genesis[FIELD]["authority"]]["policy"]["version"]


def _action(chain_id, kind, payload):
    return digest("sovereign-founder-action-v1", {"chain_id": chain_id, "kind": kind, "payload": payload})


def _decision_key(chain_id, kind, payload):
    # The same obligation cannot be routed through another allocation or
    # submitted under another amount or evidence attachment after a veto.
    if kind == DISBURSE:
        return digest("sovereign-institutional-obligation-v1",
                      {"chain_id": chain_id, "obligation": payload["obligation"]})
    return _action(chain_id, kind, payload)


def proposal_payload(kind, payload, evidence, review_until):
    """Create the payload from the complete action and its disclosure commitment."""
    return {"kind": kind, "payload": deepcopy(payload), "evidence": evidence, "review_until": review_until}


def _proposal(ledger, state, body, height):
    from .custody import _commitment
    from .ledger import LedgerError, _integer, _object

    terms = _object(body["payload"], {"kind", "payload", "evidence", "review_until"}, "institutional proposal")
    kind, payload = terms["kind"], _object(terms["payload"], label="institutional action")
    if type(kind) is not str or kind not in CATEGORIES:
        raise LedgerError("proposal requires an admitted institutional decision category")
    _commitment(terms["evidence"], "independently retained disclosure")
    _integer(terms["review_until"], height + 1, height + MAX_REVIEW_BLOCKS, "proposal review deadline")
    ledger._governance_policy(state, kind, payload)
    key = _decision_key(ledger.chain_id, kind, payload)
    entries = state[FIELD]["decisions"]
    previous = entries.get(key)
    generation = _generation(ledger._genesis, state)
    if previous is None:
        if len(entries) >= MAX_TEST_PROPOSALS:
            raise LedgerError("founder control TEST decision storage is full")
    elif (previous["status"] in ("vetoed", "executed")
            or (previous["generation"] == generation and height <= previous["review_until"])):
        raise LedgerError("this action or obligation already has a controlling decision")
    record = {**deepcopy(terms), "category": CATEGORIES[kind], "generation": generation,
              "proposer": body["actor"], "proposed_at": height,
              "action": _action(ledger.chain_id, kind, payload)}
    record["id"] = digest("sovereign-founder-proposal-v1", {"chain_id": ledger.chain_id, **record})
    return key, {**record, "status": "pending"}


def _decision(ledger, state, body, height):
    from .custody import _commitment
    from .ledger import LedgerError, _object

    payload = _object(body["payload"], {"decision_key", "proposal_id", "decision"}, "founder decision")
    key = _commitment(payload["decision_key"], "decision key")
    proposal = _commitment(payload["proposal_id"], "exact reviewed proposal")
    record = state[FIELD]["decisions"].get(key)
    if record is None or record["id"] != proposal or record["status"] == "executed":
        raise LedgerError("founder decision does not match a pending or vetoed action")
    decision = payload["decision"]
    generation = _generation(ledger._genesis, state)
    live = record["generation"] == generation and height <= record["review_until"]
    if decision == "withdraw_veto" and record["status"] == "vetoed":
        status = "pending"
    elif decision == "veto" and record["status"] != "vetoed":
        status = "vetoed"
    elif decision in ("approve", "defer") and live and record["status"] != "vetoed":
        status = "approved" if decision == "approve" else "deferred"
    else:
        raise LedgerError("requested founder decision is unavailable in the current state")
    return key, {**record, "status": status, "decided_at": height}


def review_account_intent(ledger, state, body, height):
    from .ledger import LedgerError

    if FIELD not in state:
        raise LedgerError("this genesis has no founder control authority")
    before(ledger._genesis, body)
    return (_proposal if body["kind"] == PROPOSE else _decision)(ledger, state, body, height)


def apply_account_intent(ledger, state, body, proof, height):
    from .ledger import _object

    _object(proof, set(), "founder account intent proof")
    key, record = review_account_intent(ledger, state, body, height)
    state[FIELD]["decisions"][key] = record


def require_approval(ledger, state, kind, payload, height):
    from .ledger import LedgerError

    if kind not in CATEGORIES:
        raise LedgerError("institutional intent has no category in the founder control profile")
    key = _decision_key(ledger.chain_id, kind, payload)
    record = state[FIELD]["decisions"].get(key)
    if (record is None or record["status"] != "approved"
            or record["generation"] != _generation(ledger._genesis, state)
            or not record.get("decided_at", height) < height <= record["review_until"]
            or record["action"] != _action(ledger.chain_id, kind, payload)):
        raise LedgerError("execution requires an exact, current and previously certified founder approval")
    return key, record


def disbursement_policy(ledger, state, payload):
    from .custody import _commitment
    from .ledger import LedgerError, _identifier, _integer, _object

    _object(payload, {"institution", "recipient", "amount", "obligation"}, "institutional disbursement")
    config = ledger._genesis[FIELD]
    role = _identifier(payload["institution"], "institutional allocation")
    if role not in config["spending_caps"]:
        raise LedgerError("disbursement requires one of the four institutional allocations")
    name = config["allocations"][role]
    account = state["accounts"][name]
    amount = _integer(payload["amount"], 1, label="disbursement amount")
    if amount > min(account["balance"], config["spending_caps"][role] - state[FIELD]["spent"][role]):
        raise LedgerError("disbursement exceeds the available institutional spending cap")
    recipient = _identifier(payload["recipient"], "disbursement recipient")
    target = state["accounts"].get(recipient)
    if (target is None or recipient in protected(config)
            or not ledger._account_ready(target, set(state["retired_families"]))):
        raise LedgerError("disbursement requires a separate spendable recipient")
    _commitment(payload["obligation"], "institutional obligation")
    return account["policy"]


def renewal_policy(ledger, state, payload):
    from .ledger import LedgerError, _object

    new = _object(payload, {"policy"}, "founder credential renewal")["policy"]
    authority = ledger._genesis[FIELD]["authority"]
    old = state["accounts"][authority]["policy"]
    ledger._policy(new, state["retired_families"], expected_version=old["version"] + 1,
                   admitted=ledger._admitted_algorithms(state))
    if set(new["keys"]) != set(old["keys"]) or new["threshold"] != old["threshold"]:
        raise LedgerError("founder renewal must preserve the enrolled signature families and threshold")
    ledger._ensure_distinct_keys(state, new)
    return new


def apply_governance(ledger, state, kind, body, proof, policy):
    from .ledger import proof_message

    config = ledger._genesis[FIELD]
    ledger._authorize(policy, proof, proof_message(body), state["retired_families"], all_keys=kind == RENEW)
    if kind == DISBURSE:
        payload = body["payload"]
        role, amount = payload["institution"], payload["amount"]
        state["accounts"][config["allocations"][role]]["balance"] -= amount
        state["accounts"][payload["recipient"]]["balance"] += amount
        state[FIELD]["spent"][role] += amount
    else:
        authority = state["accounts"][config["authority"]]
        retired = state[FIELD]["retired_authority_keys"]
        retired.extend(digest("founder-retired-key-v1", key) for key in authority["policy"]["keys"].values())
        retired.sort()
        authority["policy"] = deepcopy(policy)


def inspect(ledger, decision_key):
    """Read the committed proposal and calculate its effective review status."""
    from .custody import _commitment
    from .ledger import LedgerError

    key = _commitment(decision_key, "decision key")
    state = ledger.state
    record = state.get(FIELD, {}).get("decisions", {}).get(key)
    if record is None:
        raise LedgerError("institutional decision is absent from the verified history")
    status = record["status"]
    if status not in ("executed", "vetoed"):
        if record["generation"] != _generation(ledger.genesis, state):
            status = "superseded"
        elif ledger.height >= record["review_until"]:
            status = "expired"
    return {"chain_id": ledger.chain_id, "tip": ledger.tip, "height": ledger.height, "decision_key": key,
            "effective_status": status, **record}


def status(ledger):
    """Summarize constitutional allocation and authority state from a pinned ledger."""
    from .ledger import LedgerError

    config = ledger.genesis.get(FIELD)
    if config is None:
        raise LedgerError("this genesis has no founder control authority")
    state = ledger.state
    balances = {}
    for role, name in config["allocations"].items():
        balance = state["accounts"][name]["balance"]
        balances[role] = {"account": name, "balance_atoms": str(balance)}
        if role in config["spending_caps"]:
            cap = config["spending_caps"][role]
            spent = state[FIELD]["spent"][role]
            balances[role].update(spending_cap_atoms=str(cap), spent_atoms=str(spent),
                                  available_to_authorize_atoms=str(min(balance, cap - spent)))
    return {"profile": config["profile"], "chain_id": ledger.chain_id, "tip": ledger.tip, "height": ledger.height,
            "asset": ledger.genesis["native_asset"], "authority": config["authority"], "proposer": config["proposer"],
            "authority_generation": _generation(ledger.genesis, state), "allocations": balances,
            "supply_atoms": str(sum(row["balance"] for row in state["accounts"].values())),
            "decision_keys": sorted(state[FIELD]["decisions"])}
