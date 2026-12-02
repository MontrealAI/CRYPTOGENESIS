"""Versioned atomic commerce for sealed valueless Ω Asset licences."""

from cryptogenesis.codec import MAX_INT
from cryptogenesis.ledger import LedgerError, _integer, _object

from . import omega_protocol

PROFILE = "omega-assets-commerce-v1"
OFFER = "omega_quote_licence"
BUY = "omega_buy_licence"
CANCEL = "omega_cancel_quote"
INVALIDATE = "omega_invalidate_qualification"
ACTIONS = {OFFER, BUY, CANCEL, INVALIDATE}
FUEL = 1_200
MAX_WINDOW = 100_000
FIELDS = ("sequence", "seller", "revision", "amount", "deadline", "terms")
TARGET = {"contract", "code", "epoch", "buyer"}
QUOTED = set(FIELDS) - {"sequence", "seller", "revision"}
MIN_ADDRESS = MAX_INT // 2
INVALIDATED_WORD = "7"


def enabled(config):
    return config.get("omega_commerce") == PROFILE


def _keys(buyer):
    _integer(buyer, 1, (MAX_INT - MIN_ADDRESS) // len(FIELDS), "quote buyer")
    start = MAX_INT - len(FIELDS) * buyer
    return tuple(str(start + i) for i in range(len(FIELDS)))


def quote(asset, buyer):
    return dict(zip(FIELDS, (asset["words"].get(key, 0) for key in _keys(buyer))))


def _write(asset, buyer, terms, maximum):
    words = asset["words"]
    for key, value in zip(_keys(buyer), (terms[name] for name in FIELDS)):
        if value:
            words[key] = value
        else:
            words.pop(key, None)
    if len(words) > maximum:
        raise LedgerError("licence quote exceeds the contract storage budget")


def set_fields(action, data):
    if action == INVALIDATE:
        _object(data, {"contract", "code", "epoch", "description", "reason"}, "qualification invalidation")
        return
    expected = TARGET | (set(FIELDS) if action == BUY else {"sequence"} if action == CANCEL else QUOTED)
    _object(data, expected, "atomic licence fields")
    _integer(data["buyer"], 1, label="quote buyer")
    if action != CANCEL:
        _integer(data["amount"], 1, label="quote price")
        _integer(data["deadline"], 1, label="quote deadline")
        packed = _integer(data["terms"], 1, label="quoted licence rights")
        if not packed & 15 or (packed & 16 and packed & 15 != 1):
            raise LedgerError("invalid quoted licence rights")
    if action in (CANCEL, BUY):
        _integer(data["sequence"], 1, label="quote sequence")
    if action == BUY:
        _integer(data["seller"], 1, label="quote seller")
        _integer(data["revision"], 1, label="quote ownership revision")


def apply(ledger, state, actor, action, data, height):
    from . import native
    from .runtime import MAX_WORDS

    set_fields(action, data)
    compute = state["compute"]
    asset = native._target(compute["contracts"], data["contract"], data["code"], data["epoch"],
                           address_limit=native.storage_contract_limit(compute))
    if not omega_protocol.descriptor(asset["module"]) or asset["epoch"] != 1:
        raise LedgerError("commercial licences require a sealed Ω Asset")
    words = asset["words"]
    accounts = state["accounts"]
    ids = {entry["compute_id"]: name for name, entry in accounts.items()}
    signer = accounts[actor]["compute_id"]
    owner = words.get("1", asset["owner"])
    revision = words.get("2", 0) + 1
    if action == INVALIDATE:
        from . import omega_assets

        description = data["description"]
        native.commitment(data["reason"])
        if (words.get(INVALIDATED_WORD) or omega_protocol.descriptor(asset["module"])
                != omega_assets.metadata_commitment(description)):
            raise LedgerError("invalidation must match an active sealed description")
        claim = description.get("qualification")
        job = compute["jobs"].get(claim["job"]) if claim else None
        if (not job or job["status"] != "settled" or job["spec"] != claim["spec"] or job["evidence"] != claim["evidence"]
                or actor not in (job["reviewer"], job["arbiter"])):
            raise LedgerError("invalidation requires the certified qualification reviewer or arbiter")
        words[INVALIDATED_WORD] = height
        if len(words) > MAX_WORDS:
            raise LedgerError("qualification invalidation exceeds the storage budget")
        return height, 0, [{"contract": data["contract"], "kind": 9, "values": [signer, height]}]
    buyer = data["buyer"]
    if buyer not in ids:
        raise LedgerError("a quoted licence requires a native recipient")
    recorded = quote(asset, buyer)
    pending = 32 + 4 * buyer

    if action == OFFER:
        if signer != owner or buyer == owner or words.get("4") or words.get(INVALIDATED_WORD) or words.get(str(pending)):
            raise LedgerError("licence quotes require active ownership, a distinct buyer and no pending free licence")
        deadline = _integer(data["deadline"], height + 1, min(MAX_INT, height + MAX_WINDOW), "quote deadline")
        if deadline >= data["terms"] // 64:
            raise LedgerError("quote deadline must precede the exclusive licence expiry")
        sequence = _integer(recorded["sequence"] + 1, 1, label="next quote sequence")
        _write(asset, buyer, {"sequence": sequence, "seller": owner, "revision": revision,
                             **{key: data[key] for key in QUOTED}}, MAX_WORDS)
        return sequence, 0, []

    if not recorded["seller"] or data["sequence"] != recorded["sequence"]:
        raise LedgerError("the exact licence quote is no longer open")
    if action == CANCEL:
        if signer not in (owner, recorded["seller"]):
            raise LedgerError("quote cancellation requires the seller or current owner")
        _write(asset, buyer, {**dict.fromkeys(FIELDS, 0), "sequence": recorded["sequence"]}, MAX_WORDS)
        return recorded["sequence"], 0, []

    if any(data[key] != recorded[key] for key in FIELDS):
        raise LedgerError("the signed price or licence terms differ from the certified quote")
    if (signer != buyer or owner != recorded["seller"] or revision != recorded["revision"]
            or height > recorded["deadline"] or words.get("4") or words.get(INVALIDATED_WORD) or words.get(str(pending))):
        raise LedgerError("licence quote is stale or the signer has no purchase authority")
    amount = recorded["amount"]
    if accounts[actor]["balance"] < amount:
        raise LedgerError("insufficient native balance for the exact licence price")

    # Require the existing sealed acceptance logic to agree with the certified
    # quote. The caller supplies a staged state and discards it on any failure.
    _write(asset, buyer, {**dict.fromkeys(FIELDS, 0), "sequence": recorded["sequence"]}, MAX_WORDS)
    words[str(pending)], words[str(pending + 1)] = recorded["terms"], revision
    _, used, events = native._run(ledger, state, actor, "invoke", {
        "contract": data["contract"], "code": data["code"], "epoch": data["epoch"], "value": 0,
        "dependencies": {}, "call": {"operation": 4, "args": [recorded["terms"], revision, 0], "fuel": FUEL},
    }, height)
    accounts[actor]["balance"] -= amount
    native._payment(ledger, state, ids[owner], amount)
    return recorded["sequence"], used, events


def validate_snapshot(asset, account_ids, height):
    """Verify active offer slots before accepting an authenticated checkpoint."""
    reserved = {int(k) for k in asset["words"] if int(k) >= MIN_ADDRESS}
    if INVALIDATED_WORD in asset["words"]:
        _integer(asset["words"][INVALIDATED_WORD], 1, height, "certified invalidation height")
    buyers = set()
    for key in reserved:
        buyer = (MAX_INT - key - 1) // len(FIELDS) + 1
        if buyer not in account_ids or str(key) not in _keys(buyer):
            raise LedgerError("invalid snapshot licence quote address")
        buyers.add(buyer)
    for buyer in buyers:
        record = quote(asset, buyer)
        _integer(record["sequence"], 1, label="snapshot quote sequence")
        if record["seller"]:
            set_fields(BUY, {"contract": 1, "code": asset["code"], "epoch": 1, "buyer": buyer, **record})
            if record["seller"] not in account_ids or record["seller"] == buyer or record["deadline"] >= record["terms"] // 64:
                raise LedgerError("invalid snapshot licence quote")
        elif any(record[k] for k in FIELDS if k != "sequence"):
            raise LedgerError("a closed quote retains active terms")


def purchase_receipt(ledger, packet):
    """Export the exact purchase packet and its certified application receipt."""
    from cryptogenesis.submission import transaction_id
    from . import native_sdk

    transaction = transaction_id(packet)
    result = {"packet": packet, "record": native_sdk.record_proof(ledger, "receipts", transaction)}
    return {"root": ledger.state_commitment(), "proof": result,
            "settlement": verify_purchase(result, ledger.state_commitment(), financial="financial_authority" in ledger.genesis)}


def verify_purchase(proof, trusted_root, *, financial=False):
    """Verify settlement under a root already authenticated by native finality."""
    from cryptogenesis.submission import transaction_id
    from . import native_sdk

    _object(proof, {"packet", "record"}, "atomic licence receipt")
    packet = _object(proof["packet"], label="certified purchase packet")
    body = _object(packet.get("body"), label="certified purchase transaction")
    payload = _object(body.get("payload"), label="certified purchase payload")
    if body.get("kind") != "compute" or payload.get("action") != BUY:
        raise LedgerError("the receipt does not commit to a paid licence purchase")
    details = payload["input"]
    set_fields(BUY, details)
    transaction = transaction_id(packet)
    record = native_sdk.verify_record_proof(proof["record"], trusted_root, "receipts", transaction)
    if record["action"] != BUY or record["fee"] != payload["fee"]:
        raise LedgerError("the proof is not the exact purchase receipt")
    if record["status"] == "committed":
        grant = {"contract": details["contract"], "kind": 4, "values": [details["buyer"], details["terms"]]}
        if record["result"] != details["sequence"] or grant not in record["events"]:
            raise LedgerError("the receipt does not prove the corresponding licence grant")
        proceeds = details["amount"]
    elif record["status"] == "reverted":
        proceeds = 0
    else:
        raise LedgerError("unknown purchase outcome")
    amount_field = "paid_base_units" if financial else "paid_test_units"
    return {"transaction": transaction, "height": record["height"], "status": record["status"],
            "chain_id": body["chain_id"], "contract": details["contract"], "buyer": body["actor"], "seller_id": details["seller"],
            "price": details["amount"], "terms": details["terms"], amount_field: proceeds, "fee": record["fee"]}
