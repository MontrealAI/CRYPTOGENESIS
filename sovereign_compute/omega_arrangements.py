"""Voluntary productive service terms connected to existing native Job escrow."""

from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object

from . import native, native_jobs, native_sdk, omega_assets, omega_meter
from .workflow import Workbench


SCHEMA = "sovereign.omega-service-agreement.v1"


def validate(ledger, document, asset):
    _object(document, {"schema", "asset", "description", "input", "acceptance", "sponsor", "worker", "reviewer",
                       "arbiter", "job", "amount", "expires"}, "productive service arrangement")
    if document["schema"] != SCHEMA:
        raise LedgerError("unknown productive service terms")
    for key in ("asset", "description", "input", "acceptance"):
        native.commitment(document[key])
    for key in ("sponsor", "worker", "reviewer", "arbiter", "job"):
        _identifier(document[key], "agreement principal or Job")
    _integer(document["amount"], 1, label="agreed Job escrow")
    _integer(document["expires"], 1, label="agreed Job deadline")
    view = omega_assets.inspect(ledger, asset["contract"], asset["description"], account=document["worker"])
    if (view["id"], view["commitment"]) != (document["asset"], document["description"]):
        raise LedgerError("agreement differs from the certified productive asset")
    return view, digest("sovereign-omega-service-agreement-v1", document)


def commission(ledger, document, asset):
    view, commitment = validate(ledger, document, asset)
    if not view["principal"]["can_operate"] or view["qualification"] != "exact-settled-job":
        raise LedgerError("service commissioning requires a scoped right and certified qualification reference")
    licence = view["principal"]["licence"]
    needs_licence = (view["principal"]["id"] != view["owner_id"] or view["exclusive_operator_id"] is not None)
    if needs_licence and document["expires"] >= licence["expires"]:
        raise LedgerError("the operating permission must cover the agreed Job deadline")
    inputs = {key: document[key] for key in ("worker", "reviewer", "arbiter", "job", "amount", "expires")}
    return Workbench._prepare(ledger, document["sponsor"], "job_commission", {**inputs, "spec": commitment})


def receipt(ledger, document, asset):
    _, commitment = validate(ledger, document, asset)
    identity = document["job"]
    root = ledger.state_commitment()
    proof = native_sdk.record_proof(ledger, "jobs", identity)
    job = native_sdk.verify_record_proof(proof, root, "jobs", identity)
    if job["spec"] != commitment or any(job[k] != document[k] for k in
                                       ("sponsor", "worker", "reviewer", "arbiter", "amount", "expires")):
        raise LedgerError("certified Job differs from the exact agreement")
    return {"height": ledger.height, "root": root, "job": job,
            "settled_test_units": native_jobs.payable(job) if job["status"] == "settled" else 0, "proof": proof}


SCHEDULE = "sovereign.omega-funded-schedule.v1"
MAX_UNITS = 32


def terms(ledger, document, asset):
    """Derive an exact capped native Job plan from an explicit periodic agreement."""
    _object(document, {"schema", "id", "kind", "asset", "description", "sponsor", "worker", "reviewer",
                       "arbiter", "price", "cap", "periods"}, "funded service schedule")
    if document["schema"] != SCHEDULE or document["kind"] not in ("subscription", "metered-operation"):
        raise LedgerError("unknown funded service schedule")
    _identifier(document["id"], "funded schedule ID")
    fields = {name: document[name] for name in ("sponsor", "worker", "reviewer", "arbiter")}
    if len({_identifier(value, "funded schedule principal") for value in fields.values()}) != len(fields):
        raise LedgerError("funded service schedules require distinct parties")
    view = omega_assets.inspect(ledger, asset["contract"], asset["description"], account=document["worker"])
    if (view["id"], view["commitment"]) != (document["asset"], document["description"]):
        raise LedgerError("funded schedule differs from the exact asset")
    price = _integer(document["price"], 1, label="price in native base units")
    cap = _integer(document["cap"], 1, label="total approved escrow ceiling")
    periods = document["periods"]
    native_jobs.bundle_steps({"steps": periods})
    commitment = digest("sovereign-omega-funded-schedule-v1", document)
    steps, total, previous = [], 0, 0
    for index, period in enumerate(periods):
        _object(period, {"start", "end", "expires", "units", "acceptance"}, "funded service period")
        start = _integer(period["start"], previous + 1, label="service window start")
        end = _integer(period["end"], start, label="service window end")
        expires = _integer(period["expires"], end + 1, label="review deadline")
        units = _integer(period["units"], 1, 1 if document["kind"] == "subscription" else MAX_UNITS, "reviewed work units")
        native.commitment(period["acceptance"])
        total += _integer(price * units, 1, label="period escrow")
        previous = end
        spec = digest("sovereign-omega-period-acceptance-v1", {"schedule": commitment, "index": index})
        steps.append({**{key: val for key, val in fields.items() if key != "sponsor"},
                      "job": f"omega-{commitment[:42]}-{index}", "amount": price * units, "expires": expires, "spec": spec})
    if total > cap:
        raise LedgerError("funded schedule exceeds the explicitly approved ceiling")
    return view, commitment, steps, total


def fund_schedule(ledger, document, asset):
    view, commitment, steps, total = terms(ledger, document, asset)
    principal = view["principal"]
    if not principal["can_operate"] or view["qualification"] != "exact-settled-job":
        raise LedgerError("funded schedule requires a currently qualified operating right")
    if principal["id"] != view["owner_id"] or view["exclusive_operator_id"] is not None:
        if steps[-1]["expires"] >= principal["licence"]["expires"]:
            raise LedgerError("the operating licence must cover all review deadlines")
    if document["periods"][0]["start"] <= ledger.height + 1:
        raise LedgerError("fund the native schedule before the first service window")
    if omega_meter.enabled(ledger.genesis["native_compute"]):
        windows = [{key: period[key] for key in omega_meter.WINDOW_FIELDS} for period in document["periods"]]
        for step, window in zip(steps, windows, strict=True):
            step["spec"] = omega_meter.specification(asset["contract"], view["commitment"], document["sponsor"],
                                                     step, document["price"], window)
        result = Workbench._prepare(ledger, document["sponsor"], omega_meter.FUND, {
            "contract": asset["contract"], "description": asset["description"], "rate": document["price"],
            "steps": steps, "windows": windows,
        })
    else:
        result = Workbench._prepare(ledger, document["sponsor"], native_jobs.BUNDLE_ACTION, {"steps": steps})
    return {**result, "schedule": commitment, "funded_test_units": total}


def native_usage(ledger, document, asset, index, operation_ids):
    """Check native operating receipts for a funded metered Job before independent review."""
    view, commitment, steps, _ = terms(ledger, document, asset)
    if document["kind"] != "metered-operation" or view["qualification"] != "exact-settled-job":
        raise LedgerError("native usage requires a currently qualified metered schedule")
    period = document["periods"][_integer(index, 0, len(steps) - 1, "service period")]
    if (type(operation_ids) is not list or len(operation_ids) != period["units"]
            or any(type(item) is not str or native.TXID.fullmatch(item) is None for item in operation_ids)
            or sorted(set(operation_ids)) != operation_ids):
        raise LedgerError("supply the exact number of distinct sorted operating receipts")
    step = steps[index]
    job = ledger.state["compute"]["jobs"].get(step["job"])
    if (not job or job.get("milestone", {}).get("plan") != native_jobs.plan(document["sponsor"], steps)
            or job["status"] not in ("open", "submitted", "approved", "rejected", "disputed")):
        raise LedgerError("metered evidence requires the exact funded reviewable period")
    state = ledger.state
    principal = view["principal"]["id"]
    for identity in operation_ids:
        receipt = state["compute"]["receipts"].get(identity)
        if not receipt or receipt["action"] != "invoke" or receipt["status"] != "committed" or not (
                period["start"] <= receipt["height"] <= period["end"]):
            raise LedgerError("metered receipt is unavailable or outside its service period")
        if not any(event["contract"] == asset["contract"] and event["kind"] == 6 and event["values"][0] == principal
                   for event in receipt["events"]):
            raise LedgerError("metered receipt belongs to a different asset or operating principal")
    evidence = digest("sovereign-omega-metered-evidence-v1", {"schedule": commitment, "period": index,
                                                                "receipts": operation_ids, "units": period["units"]})
    return {"job": step["job"], "spec": step["spec"], "evidence": evidence}


def prepare_usage(ledger, actor, action, identity, *, capability=None, decision=None, contracts=None):
    """Build a one-use unsigned intent from an authenticated metered Job."""
    identity = _identifier(identity, "metered Job ID")
    state = ledger.state
    job = state.get("compute", {}).get("jobs", {}).get(identity)
    if not job or "meter" not in job:
        raise LedgerError("choose an authenticated metered Job")
    if contracts is not None and (type(contracts) is not list or job["meter"]["contract"] not in contracts):
        raise LedgerError("the metered Job is outside the enrolled contract scope")
    fields = {"job": identity}
    if action == "operate":
        record = state["compute"]["contracts"][str(job["meter"]["contract"])]
        principal = omega_assets._actor(ledger, actor)
        sequence = omega_assets._view(record, ledger.height, principal)["principal"]["operation_sequence"] + 1
        fields.update(spec=job["spec"], sequence=sequence, capability=capability)
        action = omega_meter.OPERATE
    elif action in {"submit", "accept", "review"}:
        fields.update(spec=job["spec"], evidence=job["meter"]["root"])
        if action == "accept":
            fields["verdict"] = job["verdict"]
        if action == "review":
            fields.update(_object(decision, {"approve", "verdict"}, "metered review decision"))
        action = "job_" + action
    elif action in {"cancel", "settle", "refund", "dispute"}:
        if action == "dispute":
            fields.update(_object(decision, {"challenge"}, "metered challenge"))
        action = "job_" + action
    else:
        raise LedgerError("unknown metered Job action")
    return Workbench._prepare(ledger, actor, action, fields)


def usage_receipt(ledger, identity):
    identity = _identifier(identity, "metered Job ID")
    root = ledger.state_commitment()
    proof = native_sdk.record_proof(ledger, "jobs", identity)
    return {"root": root, "proof": proof, **verify_usage_receipt(proof, root, identity)}


def verify_usage_receipt(proof, root, identity):
    job = native_sdk.verify_record_proof(proof, root, "jobs", identity)
    if "meter" not in job:
        raise LedgerError("the certified Job does not carry native usage")
    paid = native_jobs.payable(job) if job["status"] == "settled" else 0
    return {"identity": identity, "job": job, "reviewed_test_units": paid,
            "refunded_test_units": job["amount"] - paid - job["escrow"]}
