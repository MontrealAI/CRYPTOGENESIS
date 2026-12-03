"""Agreement-bound native usage within the existing valueless Job escrow."""

from cryptogenesis.codec import MAX_INT, digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object

from . import ordinary_job_archive
from . import native_jobs, omega_commerce, omega_protocol


PROFILE = "omega-assets-usage-v1"
FUND = "omega_fund_usage"
OPERATE = "omega_meter_operate"
ACTIONS = {FUND, OPERATE}
FUEL = 1_200
FUND_FIELDS = {"contract", "description", "steps", "rate", "windows"}
WINDOW_FIELDS = {"start", "end", "units", "acceptance"}
METER_FIELDS = {"contract", "start", "end", "units", "rate", "used", "root"}


def enabled(config):
    return config.get("omega_usage") == PROFILE


def funding_steps(data):
    _object(data, FUND_FIELDS, "metered funding")
    return native_jobs.bundle_steps({"steps": data["steps"]})


def specification(contract, description, parties, step, rate, window):
    return digest("sovereign-native-omega-usage-terms-v1", {
        "contract": contract, "description": description, "sponsor": parties, "job": step["job"],
        "worker": step["worker"], "reviewer": step["reviewer"], "arbiter": step["arbiter"],
        "expires": step["expires"], "rate": rate, "window": window,
    })


def _fund(ledger, state, actor, data, height):
    from . import native, omega_assets

    steps = funding_steps(data)
    views = data["windows"]
    if type(views) is not list or len(views) != len(steps):
        raise LedgerError("funding requires one exact service window per Job")
    rate = _integer(data["rate"], 1, label="native price per operating unit")
    compute = state["compute"]
    contract = _integer(data["contract"], 1, native.storage_contract_limit(compute), "metered Asset contract")
    record = compute["contracts"].get(str(contract))
    description = data["description"]
    committed = omega_assets.metadata_commitment(description)
    if (not record or omega_protocol.descriptor(record["module"]) != committed or record["epoch"] != 1
            or record["words"].get(omega_commerce.INVALIDATED_WORD)):
        raise LedgerError("funding requires an exact active sealed Asset description")
    claim = description.get("qualification")
    certificate = ordinary_job_archive.lookup(compute, claim["job"]) if claim else None
    if (not certificate or certificate["status"] != "settled" or
            (certificate["spec"], certificate["evidence"]) != (claim["spec"], claim["evidence"])):
        raise LedgerError("funding requires the Asset's certified original qualification")
    markers = []
    previous = height
    for step, window in zip(steps, views, strict=True):
        _object(step, native_jobs.COMMISSION, "metered Job")
        _object(window, WINDOW_FIELDS, "metered service window")
        native.commitment(window["acceptance"])
        worker = state["accounts"].get(_identifier(step["worker"], "metered worker"))
        if worker is None:
            raise LedgerError("metered funding requires an existing operator")
        view = omega_assets._view(record, height, worker["compute_id"])
        principal = view["principal"]
        if not principal["can_operate"]:
            raise LedgerError("metered funding requires the enrolled operating right")
        start = _integer(window["start"], previous + 1, label="start of metered window")
        end = _integer(window["end"], start, label="end of metered window")
        expires = _integer(step["expires"], end + 1, label="metered Job deadline")
        units = _integer(window["units"], 1, MAX_INT // rate, "metered units")
        if ((principal["id"] != view["owner_id"] or view["exclusive_operator_id"] is not None)
                and end >= principal["licence"]["expires"]):
            raise LedgerError("the operating licence must cover the service window")
        expected = specification(contract, committed, actor, step, rate, window)
        if step["amount"] != rate * units or step["spec"] != expected:
            raise LedgerError("metered Job differs from the exact price, capacity or scope")
        markers.append({"contract": contract, "rate": rate, "start": start, "end": end,
                        "units": units, "used": 0, "root": None})
        previous = end
    result = native_jobs.commission_bundle(state, actor, {"steps": steps}, height)
    for step, meter in zip(steps, markers, strict=True):
        compute["jobs"][step["job"]]["meter"] = meter
    return result, 0, []


def _operate(ledger, state, actor, data, height):
    from . import native

    _object(data, {"job", "spec", "sequence", "capability"}, "agreement-bound operating intent")
    identity = _identifier(data["job"], "metered Job")
    sequence = _integer(data["sequence"], 1, label="native operation sequence")
    capability = _integer(data["capability"], 1, label="operating capability")
    compute = state["compute"]
    job = compute["jobs"].get(identity)
    meter = job.get("meter") if job else None
    if (not meter or job["spec"] != data["spec"] or actor != job["worker"] or job["status"] != "open"
            or native_jobs._predecessor(compute["jobs"], job) not in (None, "settled")
            or not meter["start"] <= height <= meter["end"] or meter["used"] >= meter["units"]):
        raise LedgerError("metered operation is outside the exact funded Job, window or capacity")
    contract = meter["contract"]
    record = compute["contracts"].get(str(contract))
    if (not record or not omega_protocol.descriptor(record["module"])
            or record["words"].get(omega_commerce.INVALIDATED_WORD)):
        raise LedgerError("the metered Asset is unavailable or its qualification was invalidated")
    _, used, events = native._run(ledger, state, actor, "invoke", {
        "contract": contract, "code": record["code"], "epoch": 1, "value": 0,
        "dependencies": {}, "call": {"operation": 6, "args": [sequence, capability, 0], "fuel": FUEL},
    }, height)
    meter["used"] += 1
    meter["root"] = digest("sovereign-native-omega-usage-receipt-v1", {
        "previous": meter["root"], "job": identity, "spec": job["spec"], "height": height,
        "actor": actor, "contract": contract, "sequence": sequence, "capability": capability,
    })
    return meter["used"], used, events


def apply(ledger, state, actor, action, data, height):
    return (_fund if action == FUND else _operate)(ledger, state, actor, data, height)


def validate_snapshot(meter, job, contracts):
    _object(meter, METER_FIELDS, "authenticated usage meter")
    contract = _integer(meter["contract"], 1, label="authenticated billed contract")
    record = contracts.get(str(contract))
    if not record or not omega_protocol.descriptor(record["module"]):
        raise LedgerError("usage meter has no sealed Asset")
    start = _integer(meter["start"], 1, label="authenticated service start")
    _integer(meter["end"], start, job["expires"] - 1, "authenticated service end")
    rate = _integer(meter["rate"], 1, label="authenticated usage price")
    units = _integer(meter["units"], 1, MAX_INT // rate, "authenticated usage maximum")
    used = _integer(meter["used"], 0, units, "authenticated usage count")
    if meter["root"] is not None:
        native_jobs._pin(meter["root"], "authenticated operating receipt")
    if (job["amount"] != rate * units or bool(used) != bool(meter["root"])
            or job["evidence"] is not None and job["evidence"] != meter["root"]
            or job["status"] == "settled" and not used):
        raise LedgerError("authenticated usage, escrow or evidence differs from the Job")
