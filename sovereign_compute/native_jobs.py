"""Deterministic escrow rules. Reviewers verify the committed evidence off chain."""

import re
from base64 import b32encode
from hashlib import sha256

from cryptogenesis.codec import MAX_INT, canonical, digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object
from cryptogenesis.state_pages import JOB_PAGE_SIZE

from . import ordinary_job_archive


MAX_JOBS = 256
COMMISSION = {"job", "worker", "reviewer", "arbiter", "spec", "amount", "expires"}
BUNDLE_ACTION = "job_milestones"
MILESTONE = {"plan", "position", "previous"}
ACTIONS = {
    "job_commission", "job_submit", "job_review", "job_dispute", "job_accept",
    "job_settle", "job_cancel", "job_refund",
}
STATUSES = {"open", "submitted", "approved", "rejected", "disputed", "accepted", "settled", "refunded"}
HASH = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")
BOUND_FIELD = "sponsor_bound_jobs"
BOUND_PROFILE = "sponsor-bound-jobs-v1"
BOUND_PREFIX = "@fc."
BOUND_ID = re.compile(r"@fc\.[a-z2-7]{51}[aq]")
SLOT = re.compile(r"[0-9a-f]{64}")


def bound_id(sponsor, slot):
    if type(slot) is not str or SLOT.fullmatch(slot) is None:
        raise LedgerError("a sponsor-bound Job needs a 256-bit entitlement slot")
    principal = _identifier(sponsor, "Job sponsor")
    raw = sha256(canonical(["sovereign-sponsor-bound-job-v1", principal, slot])).digest()
    return BOUND_PREFIX + b32encode(raw).decode("ascii").rstrip("=").lower()


def job_identifier(value, label="Job ID"):
    if type(value) is str and BOUND_ID.fullmatch(value):
        return value
    return _identifier(value, label)


def _pin(value, label):
    if type(value) is not str or HASH.fullmatch(value) is None:
        raise LedgerError(f"{label} requires a complete dual commitment")
    return value


def _commission(state, actor, identity, data, height, *, capital=False, sponsored=False, institutional=False,
                sponsor_bound=False):
    if "evolution_registry" in state:
        from cryptogenesis.validator_compensation import check_commission

        check_commission(state, actor, identity, data)
    if "frontier_institution" in state:
        from cryptogenesis.frontier_institution import is_job
        if is_job(identity) != institutional:
            raise LedgerError("institutional native Job IDs require signed instruments")
    if "contribution_pool" in state:
        from cryptogenesis.contribution_pool import JOB_PREFIX
        if identity.startswith(JOB_PREFIX) != sponsored:
            raise LedgerError("sponsored Job namespace requires a governed pool commission")
    from . import omega_capital
    if omega_capital.FIELD in state and identity.startswith(omega_capital.PREFIX) and not capital:
        raise LedgerError("capital Job identifiers require certified proceeds")
    jobs = state["compute"]["jobs"]
    accounts = state["accounts"]
    if identity.startswith(BOUND_PREFIX):
        _object(data, COMMISSION | {"capture_slot"}, "sponsor-bound Job commission")
        slot = data["capture_slot"]
        if not sponsor_bound or identity != bound_id(actor, slot):
            raise LedgerError("sponsor-bound funding requires an enrolled commission from the named sponsor")
        if (ordinary_job_archive.lookup(state["compute"], slot) or {}).get("sponsor") == actor:
            raise LedgerError("this sponsor has already funded the legacy entitlement slot")
    else:
        _object(data, COMMISSION, "Job commission")
        if SLOT.fullmatch(identity) and ordinary_job_archive.lookup(state["compute"], bound_id(actor, identity)) is not None:
            raise LedgerError("this sponsor has already funded the protected entitlement slot")
    worker = _identifier(data["worker"], "Job worker")
    reviewer = _identifier(data["reviewer"], "Job reviewer")
    arbiter = _identifier(data["arbiter"], "Job arbiter")
    if (ordinary_job_archive.lookup(state["compute"], identity) is not None or ("storage" not in state["compute"] and len(jobs) >= MAX_JOBS) or len({actor, worker, reviewer, arbiter}) != 4
            or any(account not in accounts for account in (worker, reviewer, arbiter))):
        raise LedgerError("Job requires a new ID and distinct existing principals")
    amount = _integer(data["amount"], 1, accounts[actor]["balance"], "escrow amount")
    expires = _integer(data["expires"], height + 3, min(MAX_INT, height + 100_000), "Job expiry")
    accounts[actor]["balance"] -= amount
    jobs[identity] = {"sponsor": actor, "worker": worker, "reviewer": reviewer, "arbiter": arbiter, "status": "open",
                      "spec": _pin(data["spec"], "acceptance specification"), "amount": amount,
                      "escrow": amount, "expires": expires, "evidence": None, "verdict": None,
                      "challenge": None, "reason": None}
    if identity.startswith(BOUND_PREFIX):
        jobs[identity]["capture_slot"] = slot


def bundle_steps(data):
    _object(data, {"steps"}, "milestone commission")
    steps = data["steps"]
    if type(steps) is not list or not 2 <= len(steps) <= JOB_PAGE_SIZE:
        raise LedgerError("milestone commission must fit the signed Job page size")
    return steps


def plan(sponsor, steps):
    return digest("sovereign-native-milestone-plan-v1", {"sponsor": sponsor, "steps": steps})


def commission_bundle(state, actor, data, height):
    steps = bundle_steps(data)
    jobs = state["compute"]["jobs"]
    ordered = []
    previous_expiry = height
    total = 0
    balance = state["accounts"][actor]["balance"]
    for step in steps:
        _object(step, COMMISSION, "milestone Job")
        identity = _identifier(step["job"], "milestone Job ID")
        if identity in jobs or identity in ordered:
            raise LedgerError("milestone Job ID is already in use")
        total += _integer(step["amount"], 1, balance, "milestone escrow amount")
        previous_expiry = _integer(step["expires"], previous_expiry + 3, min(MAX_INT, height + 100_000),
                                   "milestone deadline")
        ordered.append(identity)
    if total > balance:
        raise LedgerError("insufficient native balance for all milestone escrows")
    plan_id = plan(actor, steps)
    previous = None
    for position, step in enumerate(steps):
        identity = step["job"]
        _commission(state, actor, identity, step, height)
        jobs[identity]["milestone"] = {"plan": plan_id, "position": position, "previous": previous}
        previous = identity
    return len(steps)


def _predecessor(jobs, job):
    milestone = job.get("milestone")
    if milestone and milestone["previous"] is not None:
        return jobs[milestone["previous"]]["status"]
    return None


def payable(job):
    meter = job.get("meter")
    return meter["used"] * meter["rate"] if meter else job["amount"]


def apply(state, actor, action, data, height, credit, *, sponsor_bound=False):
    identity = job_identifier(data.get("job"))
    if action == "job_commission":
        _commission(state, actor, identity, data, height, sponsor_bound=sponsor_bound)
        return
    job = ordinary_job_archive.lookup(state["compute"], identity)
    if job is None:
        raise LedgerError("unknown Job")
    phase = job["status"]
    predecessor = _predecessor(state["compute"]["jobs"], job)
    sponsor, worker, reviewer = job["sponsor"], job["worker"], job["reviewer"]
    meter = job.get("meter")
    if phase in {"settled", "refunded"}:
        raise LedgerError("Job escrow already resolved")
    if action == "job_submit":
        _object(data, {"job", "spec", "evidence"}, "Job evidence")
        if (actor != worker or phase != "open" or predecessor not in (None, "settled")
                or height > job["expires"] or data["spec"] != job["spec"]):
            raise LedgerError("evidence requires the commissioned worker and frozen acceptance specification")
        if meter and (not meter["used"] or data["evidence"] != meter["root"]
                      or height <= meter["end"] and meter["used"] < meter["units"]):
            raise LedgerError("bill the exact certified usage after the window closes or its capacity is used")
        job.update(evidence=_pin(data["evidence"], "submitted evidence"), status="submitted")
    elif action == "job_review":
        _object(data, {"job", "spec", "evidence", "verdict", "approve"}, "Job verdict")
        eligible = (phase == "submitted" and actor == reviewer) or (phase == "disputed" and actor == job["arbiter"])
        if (not eligible or height > job["expires"] or type(data["approve"]) is not bool
                or data["spec"] != job["spec"] or data["evidence"] != job["evidence"]):
            raise LedgerError("verdict requires the named reviewer and the exact Job evidence")
        verdict = _pin(data["verdict"], "review verdict")
        if verdict == job["verdict"]:
            raise LedgerError("a dispute requires a fresh verdict")
        job.update(status="approved" if data["approve"] else "rejected", verdict=verdict)
    elif action == "job_dispute":
        _object(data, {"job", "challenge"}, "Job dispute")
        if (actor not in {worker, sponsor} or phase not in {"submitted", "approved", "rejected"}
                or job["challenge"] is not None or height >= job["expires"]):
            raise LedgerError("this Job cannot enter a challenge")
        job.update(challenge=_pin(data["challenge"], "challenge evidence"), status="disputed")
    elif action == "job_accept":
        _object(data, {"job", "spec", "evidence", "verdict"}, "beneficiary acceptance")
        if (actor != sponsor or phase != "approved" or height > job["expires"] or data["spec"] != job["spec"]
                or data["evidence"] != job["evidence"] or data["verdict"] != job["verdict"]):
            raise LedgerError("acceptance requires the sponsor and exact approved evidence")
        job["status"] = "accepted"
    else:
        _object(data, {"job"}, "Job escrow resolution")
        if action == "job_settle" and actor in {worker, sponsor} and phase == "accepted":
            amount = payable(job)
            credit(worker, amount)
            if amount < job["escrow"]:
                credit(sponsor, job["escrow"] - amount)
            job.update(escrow=0, status="settled", reason="accepted")
        elif action == "job_cancel" and actor == worker and phase == "open":
            if meter and meter["used"]:
                raise LedgerError("an operating period with usage requires normal review or an expiry refund")
            credit(sponsor, job["escrow"])
            job.update(escrow=0, status="refunded", reason="worker-cancelled")
        elif action == "job_cancel" and meter and actor == sponsor and phase == "open" and height < meter["start"]:
            credit(sponsor, job["escrow"])
            job.update(escrow=0, status="refunded", reason="sponsor-cancelled-before-service")
        elif (action == "job_refund" and actor in {worker, sponsor}
              and (height > job["expires"] or predecessor == "refunded") and phase in {
                "open", "submitted", "approved", "rejected", "disputed"}):
            credit(sponsor, job["escrow"])
            reason = "prerequisite-refunded" if predecessor == "refunded" else "expired"
            job.update(escrow=0, status="refunded", reason=reason)
        else:
            raise LedgerError("Job escrow is not eligible for this resolution")


def validate_snapshot(jobs, accounts, *, milestones=False, usage_contracts=None, capital=False,
                      sponsor_bound=False, linked=False):
    groups = {}
    for identity, job in jobs.items():
        job_identifier(identity)
        fields = {"sponsor", "worker", "reviewer", "arbiter", "status", "spec", "amount",
                  "escrow", "expires", "evidence", "verdict", "challenge", "reason"}
        if identity.startswith(BOUND_PREFIX):
            slot = job.get("capture_slot")
            if (not sponsor_bound or identity != bound_id(job.get("sponsor"), slot)
                    or jobs.get(slot, {}).get("sponsor") == job["sponsor"]
                    or "meter" in job or "milestone" in job):
                raise LedgerError("snapshot conflicts with the sponsor-bound Job entitlement")
            fields.add("capture_slot")
        if capital:
            from . import omega_capital
            if identity.startswith(omega_capital.PREFIX):
                fields.add("capital")
                if "capital" not in job:
                    raise LedgerError("capital Job requires its certified basis")
                omega_capital.validate_job(identity, job, accounts)
        if milestones and "milestone" in job:
            fields.add("milestone")
        if usage_contracts is not None and "meter" in job:
            fields.add("meter")
        routed = linked and "route" in job
        if routed:
            fields.add("route")
        _object(job, fields, "authenticated Job")
        if "milestone" in job:
            record = _object(job["milestone"], MILESTONE, "milestone placement")
            plan_id = _pin(record["plan"], "milestone plan")
            position = _integer(record["position"], 0, JOB_PAGE_SIZE - 1, "milestone position")
            if record["previous"] is not None:
                _identifier(record["previous"], "milestone predecessor")
            groups.setdefault(plan_id, []).append((position, identity))
        principals = {_identifier(job[key]) for key in ("sponsor", "worker", "reviewer", "arbiter")}
        phase = _identifier(job["status"], "Job status")
        pending = routed and phase == "in_transit"
        if len(principals) != 4 or not principals.issubset(accounts) or (phase not in STATUSES and not pending):
            raise LedgerError("invalid authenticated Job principals or phase")
        _pin(job["spec"], "acceptance specification")
        for name in ("evidence", "verdict", "challenge"):
            if job[name] is not None:
                _pin(job[name], name)
        amount = _integer(job["amount"], 1, label="Job amount")
        _integer(job["expires"], 1, label="Job expiry")
        if _integer(job["escrow"], label="Job escrow") != (0 if pending or phase in {"settled", "refunded"} else amount):
            raise LedgerError("Job escrow differs from its phase")
        valid_reasons = {"settled": {"accepted"}, "refunded": {"expired", "worker-cancelled"}}
        if "milestone" in job:
            valid_reasons["refunded"].add("prerequisite-refunded")
        if "meter" in job:
            from . import omega_meter

            if "milestone" not in job:
                raise LedgerError("native usage requires a certified milestone")
            omega_meter.validate_snapshot(job["meter"], job, usage_contracts)
            valid_reasons["refunded"].add("sponsor-cancelled-before-service")
        if routed:
            from cryptogenesis import linked_federation
            linked_federation.validate_route(job)
            valid_reasons["refunded"].add("remote-cancelled")
        if job["reason"] not in valid_reasons.get(phase, {None}):
            raise LedgerError("Job escrow resolution reason differs from its phase")
        if phase in {"approved", "rejected", "accepted", "settled"} and not job["verdict"]:
            raise LedgerError("Job decision requires a review commitment")
        if phase in {"submitted", "approved", "rejected", "disputed", "accepted", "settled"} and not job["evidence"]:
            raise LedgerError("Job phase requires an evidence commitment")
    for plan_id, ordered in groups.items():
        ordered.sort()
        if not 2 <= len(ordered) <= JOB_PAGE_SIZE:
            raise LedgerError("milestone plan is incomplete")
        steps, previous = [], None
        sponsor = jobs[ordered[0][1]]["sponsor"]
        for expected, (position, identity) in enumerate(ordered):
            job = jobs[identity]
            if (position != expected or job["sponsor"] != sponsor or job["milestone"]["previous"] != previous
                    or previous is not None and job["expires"] < jobs[previous]["expires"] + 3):
                raise LedgerError("milestone plan does not reproduce its frozen order and terms")
            predecessor = _predecessor(jobs, job)
            if (job["status"] not in ("open", "refunded") and predecessor not in (None, "settled")
                    or job["reason"] == "prerequisite-refunded" and predecessor != "refunded"):
                raise LedgerError("milestone progress differs from its predecessor")
            steps.append({key: identity if key == "job" else job[key] for key in COMMISSION})
            previous = identity
        if plan(sponsor, steps) != plan_id:
            raise LedgerError("milestone plan does not match its certified commitment")
