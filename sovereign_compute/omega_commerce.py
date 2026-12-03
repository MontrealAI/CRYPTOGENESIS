"""Versioned atomic commerce for sealed valueless Ω Asset licences."""

from cryptogenesis import native_accounts
from cryptogenesis.codec import MAX_INT
from cryptogenesis.ledger import LedgerError, _integer, _object

from . import ordinary_job_archive
from . import omega_protocol

PROFILE = "omega-assets-commerce-v1"
LOT_PROFILE = "omega-assets-commerce-fungible-lots-v1"
PAYMENT = ("payment_contract", "payment_lot")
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
    return config.get("omega_commerce") in (PROFILE, LOT_PROFILE)


def _keys(buyer):
    _integer(buyer, 1, (MAX_INT - MIN_ADDRESS) // len(FIELDS), "quote buyer")
    start = MAX_INT - len(FIELDS) * buyer
    return tuple(str(start + i) for i in range(len(FIELDS)))


def _payment_keys(buyer):
    # The sealed guest uses low addresses. V1 quotes occupy the upper half.
    # Settlement uses two cells per registered account in a disjoint range.
    start = MIN_ADDRESS // 2 + 2 * buyer
    return str(start), str(start + 1)


def payment_fields(data):
    """Both payment coordinates must be signed together. Omission means native."""
    _object(data, label="licence settlement fields")
    if not any(key in data for key in PAYMENT):
        return set()
    for key in PAYMENT:
        _integer(data.get(key), 1, label=key)
    return set(PAYMENT)


def quote(asset, buyer):
    words = asset["words"]
    record = dict(zip(FIELDS, (words.get(key, 0) for key in _keys(buyer))))
    payment = {name: words[key] for name, key in zip(PAYMENT, _payment_keys(buyer)) if key in words}
    payment_fields(payment)
    return {**record, **payment}


def _write(asset, buyer, terms, maximum):
    words = asset["words"]
    for key, name in zip((*_keys(buyer), *_payment_keys(buyer)), (*FIELDS, *PAYMENT)):
        value = terms.get(name, 0)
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
    if action in (OFFER, BUY):
        expected.update(payment_fields(data))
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
        job = ordinary_job_archive.lookup(compute, claim["job"]) if claim else None
        if (not job or job["status"] != "settled" or job["spec"] != claim["spec"] or job["evidence"] != claim["evidence"]
                or actor not in (job["reviewer"], job["arbiter"])):
            raise LedgerError("invalidation requires the certified qualification reviewer or arbiter")
        words[INVALIDATED_WORD] = height
        if len(words) > MAX_WORDS:
            raise LedgerError("qualification invalidation exceeds the storage budget")
        return height, 0, [{"contract": data["contract"], "kind": 9, "values": [signer, height]}]
    buyer = data["buyer"]
    if native_accounts.compute_name(accounts, buyer) is None:
        raise LedgerError("a quoted licence requires a native recipient")
    recorded = quote(asset, buyer)
    pending = 32 + 4 * buyer

    # The concrete method is fixed by this genesis extension: a first-epoch
    # reference collection, with an already defined transferable fungible lot.
    # Upgrading the collection invalidates outstanding purchases; cancellation
    # still works even when the old payment method has become unavailable.
    if payment_fields(data):
        from . import assets

        if ledger._genesis["native_compute"].get("omega_commerce") != LOT_PROFILE:
            raise LedgerError("application settlement is disabled at this genesis")
        collection = native._target(compute["contracts"], data["payment_contract"], assets.CODE, 1,
                                    address_limit=native.storage_contract_limit(compute))
        lot = _integer(data["payment_lot"], 1, 1024, "payment lot")
        if collection["words"].get(str(1024 + lot)) != 1:
            raise LedgerError("licence payment requires a defined fungible lot")

    if action == OFFER:
        if signer != owner or buyer == owner or words.get("4") or words.get(INVALIDATED_WORD) or words.get(str(pending)):
            raise LedgerError("licence quotes require active ownership, a distinct buyer and no pending free licence")
        deadline = _integer(data["deadline"], height + 1, min(MAX_INT, height + MAX_WINDOW), "quote deadline")
        if deadline >= data["terms"] // 64:
            raise LedgerError("quote deadline must precede the exclusive licence expiry")
        sequence = _integer(recorded["sequence"] + 1, 1, label="next quote sequence")
        _write(asset, buyer, {"sequence": sequence, "seller": owner, "revision": revision,
                             **{key: data[key] for key in QUOTED | payment_fields(data)}}, MAX_WORDS)
        return sequence, 0, []

    if not recorded["seller"] or data["sequence"] != recorded["sequence"]:
        raise LedgerError("the exact licence quote is no longer open")
    if action == CANCEL:
        if signer not in (owner, recorded["seller"]):
            raise LedgerError("quote cancellation requires the seller or current owner")
        _write(asset, buyer, {**dict.fromkeys(FIELDS, 0), "sequence": recorded["sequence"]}, MAX_WORDS)
        return recorded["sequence"], 0, []

    if payment_fields(data) != payment_fields(recorded) or any(data[key] != recorded[key] for key in recorded):
        raise LedgerError("the signed price or licence terms differ from the certified quote")
    if (signer != buyer or owner != recorded["seller"] or revision != recorded["revision"]
            or height > recorded["deadline"] or words.get("4") or words.get(INVALIDATED_WORD) or words.get(str(pending))):
        raise LedgerError("licence quote is stale or the signer has no purchase authority")
    amount = recorded["amount"]
    if not payment_fields(recorded) and accounts[actor]["balance"] < amount:
        raise LedgerError("insufficient native balance for the exact licence price")

    # Require the existing sealed acceptance logic to agree with the certified
    # quote. The caller supplies a staged state and discards it on any failure.
    _write(asset, buyer, {**dict.fromkeys(FIELDS, 0), "sequence": recorded["sequence"]}, MAX_WORDS)
    words[str(pending)], words[str(pending + 1)] = recorded["terms"], revision
    _, used, events = native._run(ledger, state, actor, "invoke", {
        "contract": data["contract"], "code": data["code"], "epoch": data["epoch"], "value": 0,
        "dependencies": {}, "call": {"operation": 4, "args": [recorded["terms"], revision, 0], "fuel": FUEL},
    }, height)
    if payment_fields(recorded):
        _, transfer_fuel, transfers = native._run(ledger, state, actor, "invoke", {
            "contract": data["payment_contract"], "code": assets.CODE, "epoch": 1, "value": 0,
            "dependencies": {}, "call": {"operation": assets.OPERATIONS["transfer"],
                                         "args": [data["payment_lot"], owner, amount], "fuel": assets.FUEL},
        }, height)
        used += transfer_fuel
        events.extend(transfers)
    else:
        accounts[actor]["balance"] -= amount
        native._payment(ledger, state, native_accounts.compute_name(accounts, owner), amount)
    return recorded["sequence"], used, events


def validate_snapshot(asset, account_ids, height, *, lot_collections=None):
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
    for cell in map(int, asset["words"]):
        if MIN_ADDRESS // 2 <= cell < MIN_ADDRESS:
            buyer = (cell - MIN_ADDRESS // 2) // 2
            if lot_collections is None or buyer not in account_ids or str(cell) not in _payment_keys(buyer):
                raise LedgerError("invalid snapshot payment asset address")
            buyers.add(buyer)
    for buyer in buyers:
        record = quote(asset, buyer)
        _integer(record["sequence"], 1, label="snapshot quote sequence")
        if payment_fields(record):
            from . import assets

            collection = lot_collections.get(str(record["payment_contract"]))
            lot = _integer(record["payment_lot"], 1, 1024, "snapshot payment lot")
            # An upgraded collection can leave a stale, cancellable quote.
            if not collection or (collection["epoch"] == 1 and
                                  (collection["code"] != assets.CODE or collection["words"].get(str(1024 + lot)) != 1)):
                raise LedgerError("snapshot quote identifies an unknown payment asset")
        if record["seller"]:
            set_fields(BUY, {"contract": 1, "code": asset["code"], "epoch": 1, "buyer": buyer, **record})
            if record["seller"] not in account_ids or record["seller"] == buyer or record["deadline"] >= record["terms"] // 64:
                raise LedgerError("invalid snapshot licence quote")
        elif any(record[k] for k in record if k != "sequence"):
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
        if payment_fields(details):
            transfer = {"contract": details["payment_contract"], "kind": 3,
                        "values": [details["payment_lot"], details["seller"]]}
            if transfer not in record["events"]:
                raise LedgerError("the receipt does not prove the corresponding fungible transfer")
        proceeds = details["amount"]
    elif record["status"] == "reverted":
        proceeds = 0
    else:
        raise LedgerError("unknown purchase outcome")
    amount_field = "paid_base_units" if financial else "paid_test_units"
    denomination = {}
    if payment_fields(details):
        from . import assets

        amount_field = "paid_application_units"
        denomination = {"payment_contract": details["payment_contract"], "payment_lot": details["payment_lot"],
                        "payment_code": assets.CODE, "payment_epoch": 1, "fee_asset": "native"}
    sponsor = payload.get("fee_sponsor", {}).get("account")
    if record.get("fee_sponsor") != sponsor:
        raise LedgerError("the certified fee payer differs from the signed purchase")
    if sponsor is not None:
        denomination["fee_sponsor"] = sponsor
    return {**denomination, "transaction": transaction, "height": record["height"], "status": record["status"],
            "chain_id": body["chain_id"], "contract": details["contract"], "buyer": body["actor"], "seller_id": details["seller"],
            "price": details["amount"], "terms": details["terms"], amount_field: proceeds, "fee": record["fee"]}
