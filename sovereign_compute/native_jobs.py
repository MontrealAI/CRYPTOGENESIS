"""Deterministic escrow rules. Reviewers verify the committed evidence off chain."""

import re

from cryptogenesis.codec import MAX_INT
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object


MAX_JOBS = 256
ACTIONS = {
    "job_commission", "job_submit", "job_review", "job_dispute", "job_accept",
    "job_settle", "job_cancel", "job_refund",
}
STATUSES = {"open", "submitted", "approved", "rejected", "disputed", "accepted", "settled", "refunded"}
HASH = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


def _pin(value, label):
    if type(value) is not str or HASH.fullmatch(value) is None:
        raise LedgerError(f"{label} requires a complete dual commitment")
    return value


def _commission(state, actor, identity, data, height):
    jobs = state["compute"]["jobs"]
    accounts = state["accounts"]
    _object(data, {"job", "worker", "reviewer", "arbiter", "spec", "amount", "expires"}, "Job commission")
    worker = _identifier(data["worker"], "Job worker")
    reviewer = _identifier(data["reviewer"], "Job reviewer")
    arbiter = _identifier(data["arbiter"], "Job arbiter")
    if (identity in jobs or ("storage" not in state["compute"] and len(jobs) >= MAX_JOBS) or len({actor, worker, reviewer, arbiter}) != 4
            or any(account not in accounts for account in (worker, reviewer, arbiter))):
        raise LedgerError("Job requires a new ID and distinct existing principals")
    amount = _integer(data["amount"], 1, accounts[actor]["balance"], "escrow amount")
    expires = _integer(data["expires"], height + 3, min(MAX_INT, height + 100_000), "Job expiry")
    accounts[actor]["balance"] -= amount
    jobs[identity] = {"sponsor": actor, "worker": worker, "reviewer": reviewer, "arbiter": arbiter, "status": "open",
                      "spec": _pin(data["spec"], "acceptance specification"), "amount": amount,
                      "escrow": amount, "expires": expires, "evidence": None, "verdict": None,
                      "challenge": None, "reason": None}


def apply(state, actor, action, data, height, credit):
    identity = _identifier(data.get("job"), "Job ID")
    if action == "job_commission":
        _commission(state, actor, identity, data, height)
        return
    job = state["compute"]["jobs"].get(identity)
    if job is None:
        raise LedgerError("unknown Job")
    phase = job["status"]
    sponsor, worker, reviewer = job["sponsor"], job["worker"], job["reviewer"]
    if phase in {"settled", "refunded"}:
        raise LedgerError("Job escrow already resolved")
    if action == "job_submit":
        _object(data, {"job", "spec", "evidence"}, "Job evidence")
        if actor != worker or phase != "open" or height > job["expires"] or data["spec"] != job["spec"]:
            raise LedgerError("evidence requires the commissioned worker and frozen acceptance specification")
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
            credit(worker, job["escrow"])
            job.update(escrow=0, status="settled", reason="accepted")
        elif action == "job_cancel" and actor == worker and phase == "open":
            credit(sponsor, job["escrow"])
            job.update(escrow=0, status="refunded", reason="worker-cancelled")
        elif action == "job_refund" and actor in {worker, sponsor} and height > job["expires"] and phase in {
                "open", "submitted", "approved", "rejected", "disputed"}:
            credit(sponsor, job["escrow"])
            job.update(escrow=0, status="refunded", reason="expired")
        else:
            raise LedgerError("Job escrow is not eligible for this resolution")


def validate_snapshot(jobs, accounts):
    for identity, job in jobs.items():
        _identifier(identity, "Job ID")
        _object(job, {"sponsor", "worker", "reviewer", "arbiter", "status", "spec", "amount", "escrow",
                      "expires", "evidence", "verdict", "challenge", "reason"}, "authenticated Job")
        principals = {_identifier(job[key]) for key in ("sponsor", "worker", "reviewer", "arbiter")}
        phase = _identifier(job["status"], "Job status")
        if len(principals) != 4 or not principals.issubset(accounts) or phase not in STATUSES:
            raise LedgerError("invalid authenticated Job principals or phase")
        _pin(job["spec"], "acceptance specification")
        for name in ("evidence", "verdict", "challenge"):
            if job[name] is not None:
                _pin(job[name], name)
        amount = _integer(job["amount"], 1, label="Job amount")
        _integer(job["expires"], 1, label="Job expiry")
        if _integer(job["escrow"], label="Job escrow") != (0 if phase in {"settled", "refunded"} else amount):
            raise LedgerError("Job escrow differs from its phase")
        valid_reasons = {"settled": {"accepted"}, "refunded": {"expired", "worker-cancelled"}}
        if job["reason"] not in valid_reasons.get(phase, {None}):
            raise LedgerError("Job escrow resolution reason differs from its phase")
        if phase in {"approved", "rejected", "accepted", "settled"} and not job["verdict"]:
            raise LedgerError("Job decision requires a review commitment")
        if phase in {"submitted", "approved", "rejected", "disputed", "accepted", "settled"} and not job["evidence"]:
            raise LedgerError("Job phase requires an evidence commitment")
