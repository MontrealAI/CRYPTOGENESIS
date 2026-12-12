"""Opt-in rotating TEST Jobs. The fifth charged action moves escrow to transit.

A sponsor signs the destination and its worker policy at funding. Submission
countersigns that funding commitment. Payment never touches a source worker
balance. The ordinary certified destination decision closes the same Job.
"""

from . import native_federation as fed
from .codec import canonical, digest
from .ledger import LedgerError, _identifier, _integer, _object

FIELD = "linked_test_jobs"
PROFILE = "rotating-escrow-payout-test-v1"
TRANSIT = "in_transit"
LINK = {"job", "funding"}


def payee(genesis, worker):
    account = genesis["accounts"].get(worker)
    if genesis.get(FIELD) != PROFILE or account is None:
        raise LedgerError("linked Job requires the worker at an enrolled destination")
    return digest("linked-test-worker-v1", [worker, account["policy"]])


def payout(identity, job):
    """Exact signed input required from the worker or sponsor after acceptance."""
    route = job["route"]
    return dict(job=identity, funding=route["funding"], acceptance=route["acceptance"],
                to=route["to"], payee=route["payee"], worker=job["worker"],
                sponsor=job["sponsor"], amount=job["amount"])


def is_dispatch(intent):
    if type(intent) is not dict or intent.get("kind") != "compute":
        return False
    payload = intent.get("payload")
    return (type(payload) is dict and payload.get("action") == "job_settle"
            and type(payload.get("input")) is dict and "funding" in payload["input"])


def _route(data, registry, origin):
    output = dict(to=data["to"], recipient=data["worker"], amount=data["amount"])
    return dict(**fed._route(output, registry, origin, data["sponsor"]),
                job=data["job"], funding=data["funding"])


def apply(ledger, state, body, height, credit):
    from sovereign_compute import native_jobs

    actor, payload = body["actor"], body["payload"]
    action, data = payload["action"], payload["input"]
    identity = native_jobs.job_identifier(data.get("job"))
    jobs = state["compute"]["jobs"]
    job = jobs.get(identity)
    if action == "job_commission" and "route" in data:
        route = _object(data["route"], {"to", "payee"}, "linked Job destination")
        registry = ledger._genesis[fed.FIELD]["registry"]
        target = _integer(route["to"], 0, registry["domains"] - 1, "linked Job destination")
        # Only immutable, allocation-authenticated genesis data is consulted.
        # Local availability of the peer's head cannot change these terms.
        history = getattr(ledger, "_rotating_federation_history", None)
        peer = history._sources.get(target) if history is not None else None
        if peer is None or target == fed.slot(ledger):
            raise LedgerError("linked Job requires a verified foreign genesis")
        worker = _identifier(data.get("worker"), "Job worker")
        if payee(peer._genesis, worker) != route["payee"]:
            raise LedgerError("linked Job worker policy differs from the destination")
        terms = {k: v for k, v in data.items() if k != "route"}
        native_jobs.apply(state, actor, action, terms, height, credit)
        jobs[identity]["route"] = dict(**route, funding=digest("linked-test-funding-v1", body),
                                       acceptance=None, entitlement=None)
        return
    if not job or "route" not in job:
        native_jobs.apply(state, actor, action, data, height, credit)
        return
    route = job["route"]
    if action == "job_submit":
        if data.get("funding") != route["funding"]:
            raise LedgerError("worker submission must endorse the signed funding and destination")
        data = {k: v for k, v in data.items() if k != "funding"}
    if action != "job_settle":
        native_jobs.apply(state, actor, action, data, height, credit)
        if action == "job_accept":
            route["acceptance"] = digest("linked-test-acceptance-v1", body)
        return
    if (job["status"] != "accepted" or actor not in {job["sponsor"], job["worker"]}
            or canonical(data) != canonical(payout(identity, job)) or "batch" in payload):
        raise LedgerError("linked Job requires its exact accepted payout in a separate certificate")
    routes = state[fed.FIELD]
    record = _route(data, ledger._genesis[fed.FIELD]["registry"], fed.slot(ledger))
    token = fed.entitlement(body, 0)
    if token in routes["outgoing"] or job["escrow"] != record["amount"]:
        raise LedgerError("linked Job escrow is absent or already reserved")
    route["entitlement"] = token
    routes["outgoing"][token] = dict(**record, status="reserved")
    routes["circulating"] -= job["escrow"]
    job.update(escrow=0, status=TRANSIT)


def destination(ledger, payload):
    _object(payload, {"entitlement", "receipt", "output"} | LINK, "linked Job decision")
    _integer(payload["output"], 0, 0, "linked Job output")
    origin, dispatch = fed._foreign(ledger, payload["receipt"], "compute")
    if not is_dispatch(dispatch):
        raise LedgerError("expected a certified linked Job payout")
    data = dispatch["payload"]["input"]
    record = _route(data, ledger._genesis[fed.FIELD]["registry"], origin)
    if (fed.entitlement(dispatch, 0) != payload["entitlement"]
            or record["destination"] != fed.slot(ledger)
            or any(payload[k] != record[k] for k in LINK)
            or payee(ledger._genesis, record["recipient"]) != data["payee"]):
        raise LedgerError("wrong linked Job, funding, entitlement or destination")
    return record


def close(state, token, record, decision, refund):
    job = state["compute"]["jobs"][record["job"]]
    if (job["status"] != TRANSIT or job["route"]["entitlement"] != token
            or any(decision[k] != record[k] for k in LINK)):
        raise LedgerError("certified decision does not close the pending linked Job")
    job.update(status="refunded" if refund else "settled", reason="remote-cancelled" if refund else "accepted")


def validate_route(job):
    route = _object(job["route"], {"to", "payee", "funding", "acceptance", "entitlement"}, "linked Job route")
    _integer(route["to"], label="linked Job destination")
    for field in ("payee", "funding"):
        fed.commitment(route[field], field)
    dispatched = job["status"] in (TRANSIT, "settled") or job["reason"] == "remote-cancelled"
    for field, required in (("acceptance", dispatched or job["status"] == "accepted"), ("entitlement", dispatched)):
        if required:
            fed.commitment(route[field], field)
        elif route[field] is not None:
            raise LedgerError("premature linked Job commitment")
    if dispatched and not (job["evidence"] and job["verdict"]):
        raise LedgerError("linked payout lacks a reviewed delivery")


def check_routes(chain, state):
    routes = state[fed.FIELD]["outgoing"]
    registry = chain._genesis[fed.FIELD]["registry"]
    linked = set()
    for identity, job in state["compute"]["jobs"].items():
        if "route" not in job:
            continue
        validate_route(job)
        target, token = job["route"]["to"], job["route"]["entitlement"]
        if target == fed.slot(chain) or target >= registry["domains"]:
            raise LedgerError("invalid linked Job destination")
        if token is None:
            continue
        expected = _route(payout(identity, job), registry, fed.slot(chain))
        expected["status"] = "reserved" if job["status"] == TRANSIT else job["status"]
        if routes.get(token) != expected or token in linked or job["escrow"] != 0:
            raise LedgerError("linked Job differs from the certified transit record")
        linked.add(token)
    if linked != {key for key, record in routes.items() if "job" in record}:
        raise LedgerError("unmatched linked Job reservation")
