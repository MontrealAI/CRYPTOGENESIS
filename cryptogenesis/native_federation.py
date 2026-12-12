"""Native TEST domains within one committed monetary allocation."""

from copy import deepcopy
import re

from .codec import canonical, digest, loads
from .ledger import (
    COMMITTEE_TEST_PROFILE, COMPONENT_TEST_PROFILE, FEDERATION_BODY_BYTES, MAX_TRANSACTIONS,
    PQ_ONLY_ALGORITHMS, PQ_ONLY_LAUNCH_PROFILE,
    PROTOCOL, SUSTAINED_ROUND_PROFILE, VALIDATORS, LedgerError,
    _BLOCK_FIELDS, _TX_FIELDS, _identifier, _integer, _object, block_message,
)


FIELD = "test_federation"
ROTATING_PROFILE = "rotating-native-test-federation-v1"
LEAF_FIELDS = {"slot", "allocation", "genesis", "roster"}
GENESIS_FIELDS = {
    "protocol", "name", "accounts", "validators", "retirement_rule", "validator_membership",
    "validator_capacity", "launch_profile", "native_asset", "round_protocol", "governors",
    "native_fees", "native_compute",
}
COMMITMENT = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}\Z")


def commitment(value, label):
    if type(value) is not str or not COMMITMENT.fullmatch(value):
        raise LedgerError(f"invalid {label} commitment")
    return value


def _leaf(slot, genesis, allocation):
    basis = {name: value for name, value in genesis.items() if name != FIELD}
    return {"slot": slot, "allocation": allocation, "genesis": digest("test-domain-genesis-v1", basis),
            "roster": digest("test-domain-roster-v1", genesis["validators"])}


def _node(leaf):
    return {"root": digest("test-domain-registry-leaf-v1", leaf), "units": leaf["allocation"]}


def _join(left, right):
    units = _integer(left["units"] + right["units"], label="federation subtree allocation")
    return {"root": digest("test-domain-registry-branch-v1", [left, right]), "units": units}


def partition(geneses, *, rotating=False):
    """Provision genesis documents bound to a single ordered allocation tree."""
    count = _integer(len(geneses), 2, label="number of genesis domains")
    leaves = []
    roster_keys = set()
    for slot, genesis in enumerate(geneses):
        if FIELD in genesis:
            raise LedgerError("federation bootstrap requires unpartitioned genesis documents")
        total = sum(_integer(account["balance"], label="genesis balance") for account in genesis["accounts"].values())
        leaves.append(_leaf(slot, genesis, _integer(total, label="domain genesis allocation")))
        for policy in genesis["validators"].values():
            for key in policy["keys"].values():
                if key in roster_keys:
                    raise LedgerError("federation bootstrap reused a validator key")
                roster_keys.add(key)
    width = 1 << (count - 1).bit_length()
    nodes = [_node(leaf) for leaf in leaves]
    nodes.extend(_node({"slot": slot, "allocation": 0}) for slot in range(count, width))
    levels = [nodes]
    while len(nodes) > 1:
        nodes = [_join(nodes[i], nodes[i + 1]) for i in range(0, len(nodes), 2)]
        levels.append(nodes)
    head = nodes[0]
    registry = {"domains": count, "supply": _integer(head["units"], 1, label="federation supply"), "root": head["root"]}
    bound = []
    for slot, genesis in enumerate(geneses):
        siblings = [level[(slot >> depth) ^ 1] for depth, level in enumerate(levels[:-1])]
        config = {"registry": registry, "member": {"leaf": leaves[slot], "siblings": siblings}}
        if rotating:
            config["profile"] = ROTATING_PROFILE
        bound.append(deepcopy({**genesis, FIELD: config}))
    return registry, bound


def _member(registry, witness):
    _object(registry, {"domains", "supply", "root"}, "federation registry")
    count = _integer(registry["domains"], 2, label="number of genesis domains")
    _integer(registry["supply"], 1, label="federation supply")
    commitment(registry["root"], "registry root")
    _object(witness, {"leaf", "siblings"}, "federation membership witness")
    leaf = _object(witness["leaf"], LEAF_FIELDS, "federation member leaf")
    slot = _integer(leaf["slot"], 0, count - 1, "genesis domain slot")
    _integer(leaf["allocation"], 0, registry["supply"], "domain allocation")
    commitment(leaf["genesis"], "domain genesis")
    commitment(leaf["roster"], "domain roster")
    siblings = witness["siblings"]
    if type(siblings) is not list or len(siblings) != (count - 1).bit_length():
        raise LedgerError("federation membership witness has the wrong depth")
    node = _node(leaf)
    for depth, sibling in enumerate(siblings):
        _object(sibling, {"root", "units"}, "federation witness sibling")
        commitment(sibling["root"], "registry sibling")
        _integer(sibling["units"], 0, registry["supply"], "registry sibling allocation")
        node = _join(sibling, node) if (slot >> depth) & 1 else _join(node, sibling)
    if node != {"root": registry["root"], "units": registry["supply"]}:
        raise LedgerError("federation membership witness differs from the allocation root")
    return leaf


def _chain_id(registry, leaf):
    return digest("fixed-native-test-domain-v1", {"registry": registry, "member": leaf})


def rotating(genesis):
    config = genesis.get(FIELD)
    return type(config) is dict and config.get("profile") == ROTATING_PROFILE


def configure(genesis, state, allocation):
    from sovereign_compute import native

    is_rotating = rotating(genesis)
    additional = {"validator_roster_review", "validator_roster_policy",
                  "validator_committee_handoff", "validator_economics"} if is_rotating else set()
    if "linked_test_jobs" in genesis:
        from . import linked_federation
        if (not is_rotating or genesis["linked_test_jobs"] != linked_federation.PROFILE
                or genesis.get("native_compute", {}).get("profile") not in (native.PROFILE, native.BATCH_PROFILE)):
            raise LedgerError("linked Jobs require explicit rotating native Compute TEST enrollment")
        additional.add("linked_test_jobs")
    capacity = COMMITTEE_TEST_PROFILE if is_rotating else COMPONENT_TEST_PROFILE
    if (set(genesis) - GENESIS_FIELDS - additional - {FIELD}
            or genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}
            or genesis.get("launch_profile") != PQ_ONLY_LAUNCH_PROFILE
            or genesis.get("round_protocol") != SUSTAINED_ROUND_PROFILE
            or genesis.get("validator_capacity") != capacity
            or (not is_rotating and len(genesis["validators"]) != VALIDATORS)
            or genesis.get("native_compute", {}).get("profile") not in {None, native.PROFILE, native.BATCH_PROFILE}):
        if is_rotating:
            raise LedgerError("federation requires its enrolled rotating dual-family native TEST profile")
        raise LedgerError("federation requires the fixed four-seat dual-family native TEST profile")
    fields = {"registry", "member", "profile"} if is_rotating else {"registry", "member"}
    config = _object(genesis[FIELD], fields, "native TEST federation")
    leaf = _member(config["registry"], config["member"])
    if leaf != _leaf(leaf["slot"], genesis, allocation):
        raise LedgerError("local TEST genesis or allocation differs from its registry leaf")
    state[FIELD] = {"outgoing": {}, "incoming": {}, "circulating": allocation}
    if is_rotating:
        return digest(ROTATING_PROFILE, {"registry": config["registry"], "member": leaf})
    return _chain_id(config["registry"], leaf)


def slot(ledger):
    return ledger._genesis[FIELD]["member"]["leaf"]["slot"]


def _output_id(reservation, index):
    return digest("test-domain-entitlement-v1", {"reservation": reservation, "output": index})


def entitlement(body, index):
    return _output_id(digest("test-domain-reservation-v1", body), index)


def reservation_payload(outputs):
    # The committed vector stays at one wire depth when later carried inside
    # the source and destination certificates of a settlement.
    return {"outputs": canonical(list(outputs)).decode("ascii")}


def _outputs(body):
    encoded = _object(body["payload"], {"outputs"}, "domain reservation")["outputs"]
    if type(encoded) is not str:
        raise LedgerError("domain reservation outputs require their canonical encoding")
    values = loads(encoded)
    if type(values) is not list or not 1 <= len(values) <= MAX_TRANSACTIONS:
        raise LedgerError("a domain reservation requires a bounded nonempty list of outputs")
    if canonical(values).decode("ascii") != encoded:
        raise LedgerError("domain reservation output encoding is not canonical")
    return values


def _route(output, registry, origin, owner):
    _object(output, {"to", "recipient", "amount"}, "domain reservation output")
    target = _integer(output["to"], 0, registry["domains"] - 1, "destination domain")
    if target == origin:
        raise LedgerError("each reservation output requires a foreign destination")
    return {"origin": origin, "destination": target, "owner": _identifier(owner, "source account"),
            "recipient": _identifier(output["recipient"], "destination account"),
            "amount": _integer(output["amount"], 1, registry["supply"], "reservation amount")}


def receipt(ledger, block):
    """Export the public membership witness and a native application certificate."""
    if rotating(ledger._genesis):
        from .rotating_federation_history import receipt_reference

        return receipt_reference(ledger, block)
    return deepcopy({"member": ledger._genesis[FIELD]["member"],
                     "validators": ledger._genesis["validators"], "block": block})


def _foreign(ledger, proof, kind, expected_slot=None):
    if rotating(ledger._genesis):
        history = getattr(ledger, "_rotating_federation_history", None)
        if history is None:
            raise LedgerError("rotating TEST receipt requires verified source history")
        return history.resolve(ledger, proof, kind, expected_slot)
    config = ledger._genesis[FIELD]
    registry = config["registry"]
    _object(proof, {"member", "validators", "block"}, "foreign native certificate")
    leaf = _member(registry, proof["member"])
    remote = leaf["slot"]
    if remote == slot(ledger) or (expected_slot is not None and remote != expected_slot):
        raise LedgerError("native receipt has the wrong peer domain")
    validators = _object(proof["validators"], label="foreign receipt validators")
    if len(validators) != VALIDATORS or digest("test-domain-roster-v1", validators) != leaf["roster"]:
        raise LedgerError("native receipt roster differs from the registry leaf")
    block = _object(proof["block"], {"body", "certificate"}, "foreign native block")
    body = _object(block["body"], _BLOCK_FIELDS, "foreign native block body")
    if len(canonical(body)) > FEDERATION_BODY_BYTES or body["chain_id"] != _chain_id(registry, leaf):
        raise LedgerError("native receipt block differs from the authenticated peer domain")
    _integer(body["protocol"], PROTOCOL, PROTOCOL, "remote protocol")
    _integer(body["height"], 1, label="remote height")
    _integer(body["epoch"], 0, 0, "fixed remote epoch")
    commitment(body["parent_hash"], "remote parent")
    commitment(body["state_root"], "remote state")
    transactions = body["transactions"]
    if type(transactions) is not list or len(transactions) != 1:
        raise LedgerError("domain receipt requires a single certified transaction")
    envelope = _object(transactions[0], {"body", "signatures", "proof", "approvals"}, "remote envelope")
    item = _object(envelope["body"], _TX_FIELDS, "remote intent")
    if item["chain_id"] != body["chain_id"] or item["kind"] != kind:
        raise LedgerError("native receipt certifies a different transition")
    approvals = _object(block["certificate"], label="foreign native certificate votes")
    if len(approvals) != 2 * len(validators) // 3 + 1 or approvals.keys() - validators.keys():
        raise LedgerError("foreign native certificate requires an exact fixed-roster quorum")
    message = block_message(body)
    for voter, signatures in approvals.items():
        policy = _object(validators[voter], {"version", "threshold", "keys"}, "foreign validator policy")
        keys = _object(policy["keys"], label="foreign validator keys")
        if set(keys) != set(PQ_ONLY_ALGORITHMS):
            raise LedgerError("foreign native vote needs both post-quantum families")
        ledger._authorize(policy, signatures, message, [], all_keys=True)
    return remote, item


def apply(ledger, state, envelope):
    body = envelope["body"]
    actor, kind, payload = body["actor"], body["kind"], body["payload"]
    if envelope["proof"]:
        raise LedgerError("domain authorization uses the signed payload and native receipt")
    domain = slot(ledger)
    registry = ledger._genesis[FIELD]["registry"]
    routes = state[FIELD]
    outgoing, incoming = routes["outgoing"], routes["incoming"]
    balance = state["accounts"][actor]
    if kind == "domain_reserve":
        reservation = digest("test-domain-reservation-v1", body)
        records = {_output_id(reservation, index): _route(value, registry, domain, actor)
                   for index, value in enumerate(_outputs(body))}
        amount = sum(record["amount"] for record in records.values())
        if amount > balance["balance"]:
            raise LedgerError("insufficient balance for all domain reservation outputs")
        if outgoing.keys() & records.keys():
            raise LedgerError("domain reservation already exists")
        balance["balance"] -= amount
        routes["circulating"] -= amount
        outgoing.update({identity: {**record, "status": "reserved"} for identity, record in records.items()})
        return

    if kind in ("domain_claim", "domain_cancel"):
        linked = "linked_test_jobs" in ledger._genesis and "job" in payload
        if not linked:
            _object(payload, {"entitlement", "output", "receipt"}, "destination transition")
        elif "entitlement" not in payload:
            raise LedgerError("linked Job requires an entitlement")
        identity = commitment(payload["entitlement"], "entitlement")
        if identity in incoming:
            raise LedgerError("incoming entitlement already has a certified decision")
        if linked:
            from . import linked_federation
            record = linked_federation.destination(ledger, payload)
        else:
            origin, reserve = _foreign(ledger, payload["receipt"], "domain_reserve")
            values = _outputs(reserve)
            index = _integer(payload["output"], 0, len(values) - 1, "certified output index")
            record = _route(values[index], registry, origin, reserve["actor"])
            if entitlement(reserve, index) != identity or record["destination"] != domain:
                raise LedgerError("certified reservation belongs to a different entitlement or destination")
        recipient = record["recipient"]
        if actor != recipient and (kind == "domain_claim" or recipient in state["accounts"]):
            raise LedgerError("only the named recipient can decide an allocated entitlement")
        claimed = kind == "domain_claim"
        if claimed:
            balance["balance"] += record["amount"]
            routes["circulating"] += record["amount"]
        incoming[identity] = {**record, "status": "claimed" if claimed else "cancelled"}
        return

    _object(payload, {"entitlement", "receipt"}, "source closure")
    identity = commitment(payload["entitlement"], "entitlement")
    record = outgoing.get(identity)
    if record is None or record["owner"] != actor or record["status"] != "reserved":
        raise LedgerError("this owner has no unresolved source reservation")
    refund = kind == "domain_refund"
    decision_kind = "domain_cancel" if refund else "domain_claim"
    _, decision = _foreign(ledger, payload["receipt"], decision_kind, record["destination"])
    fields = {"entitlement", "output", "receipt"}
    if "job" in record:
        fields.update({"job", "funding"})
    if _object(decision["payload"], fields, "certified domain decision")["entitlement"] != identity:
        raise LedgerError("remote decision references a different entitlement")
    if "job" in record:
        from . import linked_federation
        linked_federation.close(state, identity, record, decision["payload"], refund)
    if refund:
        balance["balance"] += record["amount"]
        routes["circulating"] += record["amount"]
    record["status"] = "refunded" if refund else "settled"


def local_supply(genesis, state):
    return _integer(state[FIELD]["circulating"], 0, genesis[FIELD]["registry"]["supply"], "local circulating allocation")


def reconciled_local_supply(chain, state):
    """Check local circulation against its allocation and certified entitlement records."""
    registry = chain._genesis[FIELD]["registry"]
    domain = slot(chain)
    routes = _object(state[FIELD], {"outgoing", "incoming", "circulating"}, "local federation state")
    circulation = chain._supply
    for direction, statuses in (("incoming", ("claimed", "cancelled")), ("outgoing", ("reserved", "settled", "refunded"))):
        for identity, record in _object(routes[direction], label=f"{direction} entitlements").items():
            commitment(identity, "entitlement")
            fields = {"origin", "destination", "owner", "recipient", "amount", "status"}
            if "linked_test_jobs" in chain._genesis and type(record) is dict and "job" in record:
                fields.update({"job", "funding"})
                _identifier(record["job"], "linked Job")
                commitment(record.get("funding"), "linked Job funding")
            _object(record, fields, "entitlement record")
            origin = _integer(record["origin"], 0, registry["domains"] - 1, "source domain")
            target = _integer(record["destination"], 0, registry["domains"] - 1, "destination domain")
            amount = _integer(record["amount"], 1, registry["supply"], "entitlement amount")
            _identifier(record["owner"], "source account")
            _identifier(record["recipient"], "destination account")
            status = record["status"]
            if origin == target or (target if direction == "incoming" else origin) != domain or status not in statuses:
                raise LedgerError("local federation entitlement has an invalid route or decision")
            if direction == "incoming" and status == "claimed":
                circulation += amount
            elif direction == "outgoing" and status != "refunded":
                circulation -= amount
    if "linked_test_jobs" in chain._genesis:
        from . import linked_federation
        linked_federation.check_routes(chain, state)
    if circulation != local_supply(chain._genesis, state):
        raise LedgerError("local circulation differs from certified domain entitlements")
    return circulation


def reconcile(chains, registry):
    """Reconcile a causally consistent cut of already verified domain histories."""
    from sovereign_compute.native import locked_supply

    by_slot = {}
    for chain in chains:
        index = slot(chain)
        if index in by_slot or chain._genesis[FIELD]["registry"] != registry:
            raise LedgerError("reconciliation requires one history for each pinned domain")
        by_slot[index] = chain
    if len(by_slot) != registry["domains"]:
        raise LedgerError("reconciliation lacks a pinned domain")
    spendable, application_escrow, in_transit = 0, 0, 0
    decisions = {"pending": 0, "claimed": 0, "cancelled": 0, "settled": 0, "refunded": 0}
    for chain in by_slot.values():
        spendable += sum(account["balance"] for account in chain._state["accounts"].values())
        if "compute" in chain._state:
            application_escrow += locked_supply(chain._state)
        records = chain._state[FIELD]
        reconciled_local_supply(chain, chain._state)
        for identity, record in records["incoming"].items():
            origin = by_slot[record["origin"]]._state[FIELD]["outgoing"].get(identity)
            if (origin is None or origin.keys() != record.keys()
                    or any(origin[key] != record[key] for key in record if key != "status")):
                raise LedgerError("destination decision lacks its matching certified source reservation")
        for identity, record in records["outgoing"].items():
            decision = by_slot[record["destination"]]._state[FIELD]["incoming"].get(identity)
            status = record["status"]
            if status in ("refunded", "settled"):
                required = "cancelled" if status == "refunded" else "claimed"
                if decision is None or decision["status"] != required:
                    raise LedgerError("source closure lacks its required certified destination decision")
                decisions[status] += 1
            else:
                decisions["pending" if decision is None else decision["status"]] += 1
                if decision is None or decision["status"] == "cancelled":
                    in_transit += record["amount"]
    if spendable + application_escrow + in_transit != registry["supply"]:
        raise LedgerError("global TEST supply is not conserved")
    return {"domains": len(by_slot), "supply": registry["supply"], "spendable": spendable,
            "application_escrow": application_escrow, "in_transit": in_transit, "entitlements": decisions}
