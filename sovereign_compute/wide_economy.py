"""Native Compute settlement for fixed-issue, explicitly denominated assets."""

from collections import Counter

from cryptogenesis import economic_amount as quantity, state_pages
from cryptogenesis.codec import MAX_INT, digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object


FIELD, _, MAX_RECORDS = state_pages.WIDE_SECTION
ACTION = FIELD
PROFILE = "sovereign-economic-fabric.uint256.v1"
MAX_DEPTH = 8
MAX_WINDOW = 100_000
LICENCE_FUEL = 2000
ALLOCATE = {"amount", "recipient", "domain", "deadline", "terms"}
INPUTS = {
    "issue": {"name", "supply", "terms"},
    "transfer": {"amount", "recipient"},
    "fund": ALLOCATE | {"licence"},
    "delegate": ALLOCATE | {"parent"},
    "authorize_licence": {"instrument"},
    "deliver": {"instrument", "evidence"},
    "settle": {"instrument", "evidence", "amount", "licence"},
    "refund": {"instrument", "amount"},
}
OPERATIONS = frozenset(INPUTS)


def validate_config(policy):
    _object(policy, {"profile", "domains", "issuers", "records"}, "economic fabric policy")
    if policy["profile"] != PROFILE:
        raise LedgerError("unknown economic fabric profile")
    _integer(policy["records"], 3, MAX_RECORDS, "economic record reservation")
    domains = _object(policy["domains"], label="settlement domains")
    if not 1 <= len(domains) <= 16 or any(type(owner) is not str for owner in domains.values()):
        raise LedgerError("settlement domains need enrolled reviewing accounts")
    for name, owner in domains.items():
        _identifier(name, "domain")
        _identifier(owner, "domain reviewer")
    if len(set(domains.values())) != len(domains):
        raise LedgerError("each settlement domain requires a distinct reviewer")
    issuers = policy["issuers"]
    if type(issuers) is not list or not 1 <= len(issuers) <= 16:
        raise LedgerError("economic asset issuers must be explicitly enrolled")
    for issuer in issuers:
        _identifier(issuer, "economic asset issuer")
    if issuers != sorted(set(issuers)):
        raise LedgerError("economic asset issuers must be unique and sorted")


def validate_roles(policy, accounts):
    if not (set(policy["issuers"]) | set(policy["domains"].values())) <= accounts.keys():
        raise LedgerError("economic role is absent from the native accounts")


def asset_identity(chain, issuer, name, decimals, terms):
    return digest("sovereign-economic-asset-v1", [chain, issuer, name, decimals, terms])


def _asset_name(ledger, value):
    name = _identifier(value, "economic asset name")
    native = ledger._genesis.get("native_asset", {}).get("symbol", "").casefold()
    if name.casefold() in {"sov", "test", native}:
        raise LedgerError("the economic asset name is reserved for native currency")
    return name


def _key(kind, asset, account=None):
    return f"{kind}/{asset}" if account is None else f"{kind}/{asset}/{account}"


def record_key(key):
    if type(key) is not str or len(key) > 266:
        raise LedgerError("enter a bounded economic record identity")
    kind, *parts = key.split("/")
    if (kind in ("asset", "instrument") and len(parts) == 1) or (kind == "balance" and len(parts) == 2):
        quantity.asset_id(parts[0])
        if kind == "balance":
            _identifier(parts[1], "economic balance account")
        return key
    raise LedgerError("enter asset, balance or instrument with its exact identity")


def review(ledger, payload):
    from . import omega_assets

    if payload["action"] != ACTION:
        return None
    data = payload["input"]
    read_input(data)
    config = ledger.compute_config() or {}
    if FIELD not in config:
        raise LedgerError("economic fabric is disabled at this verified head")
    context = {"signed_input": data}
    identifier = data.get("instrument", data.get("parent"))
    licence = data.get("licence")
    if identifier is not None:
        item = ledger._state["compute"][FIELD].get(_key("instrument", identifier))
        if item is None:
            raise LedgerError("economic instrument is unavailable or already closed")
        asset = ledger._state["compute"][FIELD][_key("asset", item["asset"])]
        context["certified_instrument"] = {**item, "reviewer": config[FIELD]["domains"][item["domain"]],
                                           "available": quantity.Amount(item["asset"], asset["supply"]["decimals"],
                                                                        quantity.atoms(item["available"])).record()}
        licence = item["licence"]
    if type(licence) is dict:
        context["licence_rights"] = omega_assets.decode_terms(licence["terms"])
    return context


def _licence_fields(licence):
    _object(licence, {"contract", "code", "terms", "revision"}, "exact sealed licence")
    _integer(licence["contract"], 1, label="licence contract")
    quantity.asset_id(licence["code"])
    packed = _integer(licence["terms"], 1, label="licence terms")
    if not packed & 15 or (packed & 16 and packed & 15 != 1):
        raise LedgerError("invalid sealed licence rights")
    _integer(licence["revision"], 1, label="licence ownership revision")


def read_input(data):
    op = data.get("operation")
    if type(op) is not str or op not in OPERATIONS:
        raise LedgerError("unknown economic operation")
    _object(data, INPUTS[op] | {"operation"}, "signed economic input")
    if "amount" in data:
        quantity.Amount.read(data["amount"])
    if "supply" in data:
        quantity.Amount.read(data["supply"])
    for name in ("terms", "parent", "instrument", "evidence"):
        if name in data:
            quantity.asset_id(data[name])
    for name in ("name", "recipient", "domain"):
        if name in data:
            _identifier(data[name], name)
    if "deadline" in data:
        _integer(data["deadline"], 1, label="economic deadline")
    if op == "fund" and data["licence"] is not None:
        _licence_fields(data["licence"])
    if op == "settle" and type(data["licence"]) is not bool:
        raise LedgerError("declare whether the signed settlement executes a licence")
    return op


def declared_fuel(data):
    return LICENCE_FUEL if data.get("operation") == "settle" and data.get("licence") is True else 0


def _balance(records, asset, account):
    row = records.get(_key("balance", asset, account))
    return quantity.atoms(row["atoms"]) if row is not None else 0


def _update_balance(records, asset, account, change):
    balance = _balance(records, asset, account) + change
    if not 0 <= balance <= quantity.MAX_ATOMS:
        raise LedgerError("insufficient or overflowing economic balance")
    key = _key("balance", asset, account)
    if balance:
        records[key] = {"asset": asset, "account": account, "atoms": str(balance)}
    else:
        records.pop(key, None)


def _parties(state, policy, payer, data):
    recipient = data["recipient"]
    reviewer = policy["domains"].get(data["domain"])
    if recipient not in state["accounts"] or reviewer is None or reviewer in (payer, recipient) or payer == recipient:
        raise LedgerError("funding requires distinct native payer, recipient and enrolled reviewer")


def _sealed_call(state, item, height, *, stage=False):
    from . import native, omega_assets, omega_commerce, omega_protocol

    licence = item["licence"]
    compute = state["compute"]
    record = native._target(compute["contracts"], licence["contract"], licence["code"], 1,
                            address_limit=native.storage_contract_limit(compute))
    if not omega_protocol.descriptor(record["module"]) or record["words"].get(omega_commerce.INVALIDATED_WORD):
        raise LedgerError("the exact sealed licence is unavailable")
    accounts = state["accounts"]
    view = omega_assets._view(record, height, accounts[item["payer"]]["compute_id"])
    if (view["retired"] or view["owner_id"] != accounts[item["recipient"]]["compute_id"]
            or view["ownership_revision"] != licence["revision"]
            or view["principal"]["offer_terms"]
            or item["deadline"] >= omega_assets.decode_terms(licence["terms"])["expires"]):
        raise LedgerError("sealed licence ownership, offer availability or expiry differs from the signed terms")
    if stage:
        address = 32 + 4 * accounts[item["payer"]]["compute_id"]
        record["words"][str(address)] = licence["terms"]
        record["words"][str(address + 1)] = licence["revision"]
    return {"contract": licence["contract"], "code": licence["code"], "epoch": 1, "value": 0, "dependencies": {},
            "call": {"operation": omega_assets.OPS["accept-licence"],
                     "args": [licence["terms"], licence["revision"], 0], "fuel": LICENCE_FUEL}}


def _allocate(ledger, state, records, policy, actor, body, data, money, height, parent):
    parent_id = data.get("parent")
    if parent is None:
        depth = 1
        deadline = MAX_INT
        _update_balance(records, money.asset, actor, -money.atoms)
    else:
        if parent["payer"] != actor or parent["licence"] is not None or parent["evidence"] is not None:
            raise LedgerError("only the funding signer may delegate an undelivered service instrument")
        depth = _integer(parent["depth"] + 1, 2, MAX_DEPTH, "settlement depth")
        deadline = parent["deadline"] - 1
        balance = quantity.atoms(parent["available"]) - money.atoms
        if balance < 0:
            raise LedgerError("delegation exceeds prefunded parent liability")
        parent["available"] = str(balance)
        parent["children"] += 1
    _parties(state, policy, actor, data)
    _integer(data["deadline"], height + 1, min(deadline, height + MAX_WINDOW), "economic deadline")
    identity = digest("sovereign-prefunded-instrument-v1", body)
    key = _key("instrument", identity)
    if key in records:
        raise LedgerError("economic instrument already exists")
    row = {"id": identity, "asset": money.asset, "payer": actor, "recipient": data["recipient"],
           "terms": data["terms"], "domain": data["domain"], "deadline": data["deadline"],
           "parent": parent_id, "depth": depth, "available": str(money.atoms), "children": 0,
           "evidence": None, "licence": data.get("licence"), "licence_signed": False}
    if row["licence"] is not None:
        _sealed_call(state, row, height)
    records[key] = row
    return identity


def apply(ledger, state, body, height):
    from . import native

    actor = body["actor"]
    data = body["payload"]["input"]
    operation = read_input(data)
    policy = ledger.compute_config(state)[FIELD]
    records = state["compute"][FIELD]
    item_id = data.get("instrument", data.get("parent"))
    item = records.get(_key("instrument", item_id)) if item_id else None
    if item_id is not None and item is None:
        raise LedgerError("economic instrument is unavailable or already closed")
    money = quantity.Amount.read(data["supply"] if operation == "issue" else data["amount"]) if (
        operation == "issue" or "amount" in data) else None
    identity = money.asset if money is not None else item["asset"]
    key = _key("asset", identity)
    if operation == "issue":
        _asset_name(ledger, data["name"])
        if actor not in policy["issuers"] or key in records or money.atoms == 0 or identity != asset_identity(
            ledger.chain_id, actor, data["name"], money.decimals, data["terms"]
        ):
            raise LedgerError("issuance requires a new exact identity, positive supply and an enrolled issuer")
        records[key] = {"id": identity, "issuer": actor, "name": data["name"], "terms": data["terms"],
                        "supply": money.record(), "count": 0, "gross_high": 0, "gross_low": "0", "head": identity}
        _update_balance(records, identity, actor, money.atoms)
    asset = records.get(key)
    if asset is None or (item is not None and item["asset"] != identity):
        raise LedgerError("unknown or mismatched economic asset")
    decimals = asset["supply"]["decimals"]
    value = money.in_asset(identity, decimals) if money is not None else None
    used, events, gross = 0, [], 0
    if operation == "transfer":
        recipient = data["recipient"]
        if value == 0 or recipient == actor or recipient not in state["accounts"]:
            raise LedgerError("economic transfer requires positive units and a distinct native recipient")
        _update_balance(records, identity, actor, -value)
        _update_balance(records, identity, recipient, value)
        gross = value
    elif operation in ("fund", "delegate"):
        if value == 0:
            raise LedgerError("prefunding must reserve positive economic units")
        item_id = _allocate(ledger, state, records, policy, actor, body, data, money, height, item)
    elif operation == "authorize_licence":
        if (item["licence"] is None or item["licence_signed"] or actor != item["recipient"]
                or height > item["deadline"]):
            raise LedgerError("the sealed asset owner must authorize the exact active licence")
        _sealed_call(state, item, height)
        item["licence_signed"] = True
    elif operation == "deliver":
        if actor != item["recipient"] or item["evidence"] is not None or height > item["deadline"] or item["children"]:
            raise LedgerError("only the recipient may submit final evidence for an active child-free instrument")
        if item["licence"] is not None and not item["licence_signed"]:
            raise LedgerError("licence delivery requires the asset owner's separate authorization")
        item["evidence"] = data["evidence"]
    elif operation in ("settle", "refund"):
        if item["children"] or value != quantity.atoms(item["available"]):
            raise LedgerError("closing requires no open children and the exact residual liability")
        if operation == "settle":
            if (actor != policy["domains"][item["domain"]] or height > item["deadline"]
                    or item["evidence"] != data["evidence"] or (item["licence"] is not None) != data["licence"]):
                raise LedgerError("settlement requires the enrolled reviewer, certified evidence and exact terms")
            if item["licence"] is not None:
                if not item["licence_signed"]:
                    raise LedgerError("licence requires the asset owner's separate authorization")
                _, used, events = native._run(ledger, state, item["payer"], "invoke",
                                              _sealed_call(state, item, height, stage=True), height)
            _update_balance(records, identity, item["recipient"], value)
            gross = value
        elif actor != item["payer"] or height <= item["deadline"]:
            raise LedgerError("refund requires the original payer after expiry")
        parent_id = item["parent"]
        if parent_id is not None:
            parent = records[_key("instrument", parent_id)]
            parent["children"] -= 1
            if operation == "refund":
                parent["available"] = str(quantity.Amount(identity, decimals, quantity.atoms(parent["available"])
                                                           + value).atoms)
        elif operation == "refund":
            _update_balance(records, identity, item["payer"], value)
        del records[_key("instrument", item_id)]
    if len(records) > policy["records"]:
        raise LedgerError("economic records exceed the signed reservation")
    carry, low = divmod(quantity.atoms(asset["gross_low"]) + gross, quantity.MODULUS)
    sequence = _integer(asset["count"] + 1, 1, label="economic operation sequence")
    event = {"asset": identity, "operation": operation, "instrument": item_id, "sequence": sequence,
             "amount": money.record() if money is not None else None, "previous": asset["head"]}
    event["commitment"] = digest("sovereign-economic-event-v1", [body, height, event])
    asset.update(count=sequence, gross_high=asset["gross_high"] + carry, gross_low=str(low),
                 head=event["commitment"])
    return event, used, events


def validate_receipt(event):
    _object(event, {"asset", "operation", "instrument", "sequence", "amount", "previous", "commitment"},
            "certified economic event")
    for name in ("asset", "previous", "commitment"):
        quantity.asset_id(event[name])
    if event["instrument"] is not None:
        quantity.asset_id(event["instrument"])
    _integer(event["sequence"], 1, label="economic operation sequence")
    if type(event["operation"]) is not str or event["operation"] not in OPERATIONS:
        raise LedgerError("unknown certified economic operation")
    if event["amount"] is not None and quantity.Amount.read(event["amount"]).asset != event["asset"]:
        raise LedgerError("economic receipt mixes asset identities")


def validate_snapshot(ledger, state, policy, height):
    records = _object(state["compute"][FIELD], label="economic record set")
    if len(records) > policy["records"]:
        raise LedgerError("economic records exceed the signed reservation")
    validate_roles(policy, state["accounts"])
    assets, instruments = {}, {}
    obligations, children = Counter(), Counter()
    for key, entry in records.items():
        kind = key.split("/", 1)[0]
        if kind == "asset":
            _object(entry, {"id", "issuer", "name", "terms", "supply", "count", "gross_high", "gross_low", "head"},
                    "economic asset")
            amount = quantity.Amount.read(entry["supply"])
            _asset_name(ledger, entry["name"])
            quantity.asset_id(entry["terms"])
            if (entry["issuer"] not in policy["issuers"] or amount.atoms == 0 or key != _key(kind, amount.asset)
                    or entry["id"] != amount.asset or amount.asset != asset_identity(
                        ledger.chain_id, entry["issuer"], entry["name"], amount.decimals, entry["terms"])):
                raise LedgerError("invalid certified economic asset identity or supply")
            count = _integer(entry["count"], 1, height, "economic operation count")
            high = _integer(entry["gross_high"], 0, count - 1, "economic turnover segment")
            if high * quantity.MODULUS + quantity.atoms(entry["gross_low"]) > (count - 1) * amount.atoms:
                raise LedgerError("economic turnover exceeds its supply and operation bound")
            quantity.asset_id(entry["head"])
            assets[amount.asset] = amount.atoms
        elif kind == "balance":
            _object(entry, {"asset", "account", "atoms"}, "economic balance")
            asset = quantity.asset_id(entry["asset"])
            owner = _identifier(entry["account"], "economic owner")
            balance = quantity.atoms(entry["atoms"])
            if owner not in state["accounts"] or key != _key(kind, asset, owner) or not balance:
                raise LedgerError("invalid economic balance owner or amount")
            obligations[asset] += balance
        elif kind == "instrument":
            _object(entry, {"id", "asset", "payer", "recipient", "terms", "domain", "deadline", "parent", "depth",
                            "available", "children", "evidence", "licence", "licence_signed"}, "prefunded instrument")
            identity, asset = quantity.asset_id(entry["id"]), quantity.asset_id(entry["asset"])
            if key != _key(kind, identity):
                raise LedgerError("invalid prefunded instrument identity")
            if type(entry["domain"]) is not str or type(entry["recipient"]) is not str:
                raise LedgerError("invalid instrument domain or account")
            payer = _identifier(entry["payer"], "original instrument payer")
            if payer not in state["accounts"]:
                raise LedgerError("invalid instrument payer")
            _integer(entry["deadline"], 1, min(MAX_INT, height + MAX_WINDOW), "economic deadline")
            _parties(state, policy, payer, entry)
            quantity.asset_id(entry["terms"])
            _integer(entry["depth"], 1, MAX_DEPTH, "prefunded depth")
            _integer(entry["children"], 0, policy["records"], "open instrument child count")
            if entry["evidence"] is not None:
                quantity.asset_id(entry["evidence"])
                if entry["children"]:
                    raise LedgerError("final evidence is incompatible with open children")
            if type(entry["licence_signed"]) is not bool or (entry["licence_signed"] and entry["licence"] is None):
                raise LedgerError("invalid instrument licence authorization")
            if entry["licence"] is not None:
                _licence_fields(entry["licence"])
                if (entry["children"] or entry["parent"] is not None
                        or (entry["evidence"] is not None and not entry["licence_signed"])):
                    raise LedgerError("a sealed licence cannot be subdivided")
            if entry["parent"] is not None:
                children[quantity.asset_id(entry["parent"])] += 1
            obligations[asset] += quantity.atoms(entry["available"])
            instruments[identity] = entry
        else:
            raise LedgerError("unknown economic record")
    if dict(obligations) != assets:
        raise LedgerError("economic supply differs from exact liquid balances and open liabilities")
    for identity, entry in instruments.items():
        parent = instruments.get(entry["parent"])
        if (entry["children"] != children[identity]
                or (entry["parent"] is None and entry["depth"] != 1)
                or (entry["parent"] is not None and (parent is None or parent["payer"] != entry["payer"]
                    or parent["asset"] != entry["asset"] or entry["depth"] != parent["depth"] + 1
                    or entry["deadline"] >= parent["deadline"]))):
            raise LedgerError("invalid prefunded liability hierarchy")


def reconcile(ledger):
    """Derive whole-asset conservation and authenticated turnover at the selected head."""
    state, policy = ledger._state, (ledger.compute_config() or {}).get(FIELD)
    if policy is None:
        raise LedgerError("economic fabric is disabled at this verified head")
    validate_snapshot(ledger, state, policy, ledger.height)
    liquid, liabilities = Counter(), Counter()
    records = state["compute"][FIELD]
    for key, entry in records.items():
        if key.startswith("balance/"):
            liquid[entry["asset"]] += quantity.atoms(entry["atoms"])
        elif key.startswith("instrument/"):
            liabilities[entry["asset"]] += quantity.atoms(entry["available"])
    return {entry["id"]: {"supply": entry["supply"], "liquid_atoms": str(liquid[entry["id"]]),
                          "liability_atoms": str(liabilities[entry["id"]]),
                          "gross_atoms": str(entry["gross_high"] * quantity.MODULUS
                                             + quantity.atoms(entry["gross_low"])),
                          "sequence": entry["count"], "head": entry["head"]}
            for key, entry in records.items() if key.startswith("asset/")}
