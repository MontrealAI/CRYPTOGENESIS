"""Opt-in rules for funded Frontier Reserve instruments, annual limits and native milestones."""

from . import commission_archive as archive, contribution_pool as pool, omega_reserve as reserve
from .codec import digest
from .ledger import LedgerError, _identifier, _integer, _object
from .state_pages import JOB_PAGE_SIZE
from sovereign_compute import native_jobs

FIELD = "frontier_institution"
PROFILE = "sov-valueless-frontier-institution-v1"
RECEIPT_PROFILE = "sov-valueless-frontier-institution-v2"
ISSUE = "commission_instrument"
CANCEL = "cancel_instrument"
FORMS = ("grant", "prize", "procurement", "research", "contract")
ENDOWMENT = "endowment"
END_PREFIX = "end."


def configure(genesis):
    if (genesis.get(FIELD) not in (PROFILE, RECEIPT_PROFILE) or genesis.get(archive.FIELD) != archive.PROFILE
            or pool.FIELD not in genesis or "monetary_constitution" not in genesis or "financial_authority" in genesis):
        raise LedgerError("Frontier Reserve institution requires the valueless reserve, pool and commission archive")
    return {"returned": 0} if genesis[FIELD] == RECEIPT_PROFILE else {}


def job_id(original, funding=ENDOWMENT):
    key = pool.job_id(original)
    return key if funding == "sponsored" else END_PREFIX + key[len(pool.JOB_PREFIX):]


def custody(genesis, funding):
    return genesis[pool.FIELD if funding == "sponsored" else reserve.FIELD]["account"]


def held(genesis, state, only=None):
    sources = {custody(genesis, route) for route in ((only,) if only else (ENDOWMENT, "sponsored"))}
    return sum(job["escrow"] for job in state.get("compute", {}).get("jobs", {}).values() if job["sponsor"] in sources)


def _meta(form, terms, steps):
    if form not in FORMS:
        raise LedgerError("unknown instrument form")
    reserve._sha256(terms)
    if type(steps) is not list or not 1 <= len(steps) <= JOB_PAGE_SIZE:
        raise LedgerError("funded instrument needs one native milestone group")
    source = steps[0].get("funding", ENDOWMENT) if type(steps[0]) is dict else None
    schedule = []
    for step in steps:
        fields = reserve.TERMS | {"job", "work_id"}
        if source == "sponsored":
            fields.add("funding")
        clean = {k: v for k, v in _object(step, label="instrument milestone").items()
                 if k not in ("archive_paths", "milestone", "parent")}
        _object(clean, fields, "prospective milestone")
        if clean.get("funding", ENDOWMENT) != source:
            raise LedgerError("one agreement must identify one source of working capital")
        schedule.append(clean)
    plan = digest("sov-frontier-instrument-v1", {"form": form, "terms": terms, "schedule": schedule})
    return source, [{"agreement": plan, "form": form, "terms": terms, "position": i,
                     "previous": schedule[i - 1]["job"] if i else None} for i in range(len(steps))]


def prepare(chain, index, form, terms_sha256, steps):
    """Prepare sequential archive nonmembership paths without changing the caller's index."""
    _, metadata = _meta(form, terms_sha256, steps)
    enrolled = []
    with index.staged() as staged:
        for step, placement in zip(steps, metadata, strict=True):
            row = {**step, "milestone": placement, "parent": chain.tip}
            row["archive_paths"] = staged._write(archive.opening_records(row))
            enrolled.append(row)
    return {"parent": chain.tip, "form": form, "terms": terms_sha256, "steps": enrolled}


def _return_payload(chain, payload, index):
    if chain.genesis.get(FIELD) == RECEIPT_PROFILE:
        if index is None or index.root != chain.state[reserve.FIELD]["archive"]["root"]:
            raise LedgerError("resolution requires an archive index at the current certified root")
        payload["parent"] = chain.tip
        payload["receipt_path"] = index.receipt_path(payload["job"])
    return payload


def cancel(chain, job, reason_sha256, *, index=None):
    payload = {"parent": chain.tip, "job": _identifier(job), "reason": reserve._sha256(reason_sha256)}
    return _return_payload(chain, payload, index)


def refund(chain, job, *, index=None):
    return _return_payload(chain, {"job": _identifier(job)}, index)


def _lookup(genesis, state, original):
    jobs = state.get("compute", {}).get("jobs", {})
    for source in (ENDOWMENT, "sponsored"):
        ident = job_id(original, source)
        job = jobs.get(ident)
        if job and job["sponsor"] == custody(genesis, source):
            return ident, job
    raise LedgerError("no live institutional escrow for this milestone")


def requirements(ledger, state, kind, payload):
    from . import monetary_constitution as civil

    genesis = ledger._genesis
    if FIELD not in genesis or payload.get("parent") != ledger.tip or "compute" not in state:
        raise LedgerError("institutional instruction requires the enrolled institution and exact certified parent")
    if kind == CANCEL:
        _object(payload, {"parent", "job", "reason"} | ({"receipt_path"} if genesis[FIELD] == RECEIPT_PROFILE else set()),
                "milestone cancellation")
        reserve._sha256(payload["reason"])
        _, job = _lookup(genesis, state, payload["job"])
        if job["status"] != "open":
            raise LedgerError("early cancellation requires an unsubmitted milestone and the worker's consent")
        return state["accounts"][job["worker"]]["policy"]
    _object(payload, {"parent", "form", "terms", "steps"}, "institutional mandate")
    steps = payload["steps"]
    funding, metadata = _meta(payload["form"], payload["terms"], steps)
    root = state[reserve.FIELD]["archive"]["root"]
    previous_expiry = ledger.height + 1
    total = 0
    for step, placement in zip(steps, metadata, strict=True):
        if step.get("milestone") != placement or step.get("parent") != ledger.tip:
            raise LedgerError("milestone differs from the signed original instrument")
        _integer(step["deadline"], previous_expiry + 3, ledger.height + 1 + 100_000, "milestone expiry")
        previous_expiry = step["deadline"]
        total += _integer(step["amount"], 1, label="funded milestone amount")
        root = archive.insert(root, archive.opening_records(step), step.get("archive_paths"))
    name = custody(genesis, funding)
    if total > state["accounts"][name]["balance"]:
        raise LedgerError("instrument exceeds actual unencumbered source funds")
    if total + state[civil.FIELD]["current_year_total"] + held(genesis, state) > genesis[civil.FIELD]["annual_limit"]:
        raise LedgerError("instrument exceeds the combined annual release and obligations ceiling")
    return state["accounts"][name]["policy"] if funding == "sponsored" else None


def _prune(genesis, state):
    jobs = state["compute"]["jobs"]
    owned = {custody(genesis, source) for source in (ENDOWMENT, "sponsored")}
    live_plans = {job["milestone"]["plan"] for job in jobs.values() if job["sponsor"] in owned
                  and "milestone" in job and job["status"] not in ("settled", "refunded")}
    resolved = [key for key, job in jobs.items() if job["sponsor"] in owned
                and job["status"] in ("settled", "refunded") and job.get("milestone", {}).get("plan") not in live_plans]
    for key in resolved:
        del jobs[key]


def issue(ledger, state, item, height):
    genesis, payload = ledger._genesis, item["body"]["payload"]
    steps = payload["steps"]
    funding = steps[0].get("funding", ENDOWMENT)
    sponsor = custody(genesis, funding)
    panel = genesis[reserve.FIELD]["reviewers"]
    _prune(genesis, state)
    priced = []
    for step in steps:
        reserve.issue(genesis, state, step, item["approvals"], height)
        reserve._separate(genesis[reserve.FIELD], [sponsor, step["payee"], step["beneficiary"], panel[0], panel[-1],
                          * item["approvals"]], state[reserve.FIELD]["governor_successors"])
        ident = job_id(step["job"], funding)
        terms = {"job": ident, "worker": step["payee"], "reviewer": panel[0], "arbiter": panel[-1],
                 "spec": digest("sov-sponsored-criteria-v1", step["criteria"]), "amount": step["amount"], "expires": step["deadline"]}
        native_jobs._commission(state, sponsor, ident, terms, height, sponsored=funding == "sponsored", institutional=True)
        priced.append(terms)
    if len(steps) > 1:
        connection = native_jobs.plan(sponsor, priced)
        for i, terms in enumerate(priced):
            state["compute"]["jobs"][terms["job"]]["milestone"] = {"plan": connection, "position": i,
                                                               "previous": priced[i - 1]["job"] if i else None}


def resolve(ledger, state, item, height, *, expired):
    payload = item["body"]["payload"]
    authenticated = ledger._genesis[FIELD] == RECEIPT_PROFILE
    if expired:
        _object(payload, {"job", "parent", "receipt_path"} if authenticated else {"job"}, "milestone refund")
        if authenticated and payload["parent"] != ledger.tip:
            raise LedgerError("refund witness must name the certified parent")
        if item["proof"]:
            raise LedgerError("expired milestone refund takes no arbitrary proof")
    ident, job = _lookup(ledger._genesis, state, payload["job"])
    def credit(name, amount):
        state["accounts"][name]["balance"] += amount
    if expired:
        native_jobs.apply(state, job["sponsor"], "job_refund", {"job": ident}, height, credit)
    else:
        native_jobs.apply(state, job["worker"], "job_cancel", {"job": ident}, height, credit)
    book = state[reserve.FIELD]
    if authenticated:
        order = book["commissions"].get(payload["job"])
        if order is None or "reward_height" in order:
            raise LedgerError("escrow return requires an outstanding signed commission")
        record = archive.returned_record(order, item, height)
        book["archive"]["root"] = archive.insert(book["archive"]["root"],
            [("receipt", payload["job"], record)], [payload["receipt_path"]])
        state[FIELD]["returned"] += 1
    book["commissions"].pop(payload["job"], None)


def finish(ledger, state, item, order, height):
    data = item["body"]["payload"]
    ident, job = _lookup(ledger._genesis, state, data["job"])
    reviews = item["proof"]["reviewers"]
    facts = {"job": ident, "spec": job["spec"], "evidence": digest("sov-sponsored-evidence-v1", data["evidence"])}
    if job["escrow"] != order["amount"] or job["status"] in ("settled", "refunded"):
        raise LedgerError("institutional milestone is no longer payable")
    def credit(name, amount):
        state["accounts"][name]["balance"] += amount
    if job["status"] == "open":
        native_jobs.apply(state, job["worker"], "job_submit", facts, height, credit)
    if job["evidence"] != facts["evidence"]:
        raise LedgerError("award differs from the independently submitted native Job evidence")
    if job["status"] == "rejected" or job["status"] == "submitted" and job["reviewer"] not in reviews:
        native_jobs.apply(state, job["worker"], "job_dispute", {"job": ident,
                          "challenge": digest("sov-sponsored-referred-claim-v1", data)}, height, credit)
    reviewer = job["arbiter"] if job["challenge"] is not None else job["reviewer"]
    if reviewer not in reviews:
        raise LedgerError("award needs the assigned independent reviewer or appellate arbiter")
    if job["status"] in ("submitted", "disputed"):
        native_jobs.apply(state, reviewer, "job_review", {**facts, "approve": True,
                          "verdict": digest("sov-sponsored-acceptance-v1", data)}, height, credit)
    native_jobs.apply(state, job["sponsor"], "job_accept", {**facts, "verdict": job["verdict"]}, height, credit)
    native_jobs.apply(state, job["worker"], "job_settle", {"job": ident}, height, credit)
    if order.get("funding") == "sponsored":
        pool._increase(state[pool.FIELD], "paid", order["amount"])
    else:
        state[reserve.FIELD]["paid"] += order["amount"]


def check_step_metadata(step):
    meta = _object(step.get("milestone"), {"agreement", "form", "terms", "position", "previous"}, "archived milestone terms")
    from .custody import _commitment
    _commitment(meta["agreement"], "instrument ID")
    if meta["form"] not in FORMS:
        raise LedgerError("invalid recorded legal form")
    reserve._sha256(meta["terms"])
    _integer(meta["position"], 0, JOB_PAGE_SIZE - 1, "milestone position")
    if meta["position"] == 0:
        if meta["previous"] is not None:
            raise LedgerError("first milestone cannot have a predecessor")
    else:
        _identifier(meta["previous"], "previous work order")


def is_job(identity):
    return isinstance(identity, str) and identity.startswith((END_PREFIX, pool.JOB_PREFIX))


def permits_submission(ledger, state, identity):
    job = state.get("compute", {}).get("jobs", {}).get(identity)
    if (FIELD not in ledger._genesis or not is_job(identity) or not job or job["status"] != "open"
            or native_jobs._predecessor(state["compute"]["jobs"], job) not in (None, "settled")):
        raise LedgerError("institutional evidence requires the commissioned payable milestone")
    return True


def validate_snapshot(genesis, state):
    if FIELD not in genesis:
        return
    authenticated = genesis[FIELD] == RECEIPT_PROFILE
    _object(state[FIELD], {"returned"} if authenticated else set(), "institutional profile state")
    outstanding = set()
    jobs = state.get("compute", {}).get("jobs", {})
    panel = genesis[reserve.FIELD]["reviewers"]
    for identity, job in jobs.items():
        if is_job(identity) and (job["reviewer"], job["arbiter"]) != (panel[0], panel[-1]):
            raise LedgerError("institutional review seats differ from the enrolled panel")
        if identity.startswith(END_PREFIX) != (job["sponsor"] == custody(genesis, ENDOWMENT)):
            raise LedgerError("endowment escrow namespace differs from its source")
    for original, order in state[reserve.FIELD]["commissions"].items():
        check_step_metadata(order)
        if "reward_height" not in order:
            identity, job = _lookup(genesis, state, original)
            outstanding.add(identity)
            if identity != job_id(original, order.get("funding", ENDOWMENT)):
                raise LedgerError("escrow is pledged against the wrong funding source")
            position = order["milestone"]["position"]
            earlier = order["milestone"]["previous"]
            expected_predecessor = job_id(earlier, order.get("funding", ENDOWMENT)) if earlier else None
            placement = job.get("milestone", {})
            if placement.get("position", 0) != position or placement.get("previous") != expected_predecessor:
                raise LedgerError("work order differs from the funded milestone schedule")
            if (job["worker"] != order["payee"] or job["amount"] != order["amount"] or job["escrow"] != order["amount"]
                    or job["expires"] != order["deadline"] or job["spec"] != digest("sov-sponsored-criteria-v1", order["criteria"])):
                raise LedgerError("active obligation differs from the funded native escrow")
    if authenticated:
        archive_state = state[reserve.FIELD]["archive"]
        returned = _integer(state[FIELD]["returned"], 0, archive_state["issued"], "archived escrow returns")
        funded = {identity for identity, job in jobs.items() if is_job(identity) and job["escrow"]}
        if funded != outstanding or len(funded) + archive_state["settled"] + returned != archive_state["issued"]:
            raise LedgerError("archive outcomes, outstanding commissions and funded native escrows disagree")
