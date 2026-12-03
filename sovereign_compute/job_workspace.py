"""Read certified Job roles and stage explicit native wallet decisions."""

from itertools import islice

from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError, _identifier, _object

from . import ordinary_job_archive
from . import native, native_jobs, native_sdk
from .workflow import Workbench


ROLES = ("sponsor", "worker", "reviewer", "arbiter")
ACTIONS = ("submit", "review", "dispute", "accept", "settle", "cancel", "refund")
PAGE_SIZE = 12


def _jobs(ledger, account):
    _identifier(account, "selected native participant")
    state = ledger.state
    if account not in state["accounts"] or "compute" not in state:
        raise LedgerError("choose a certified account on a native Compute network")
    return ordinary_job_archive.records(state["compute"])


def _participant(jobs, identity, account):
    native_jobs.job_identifier(identity, "certified Job ID")
    job = jobs.get(identity)
    if job is None or not any(job[role] == account for role in ROLES):
        raise LedgerError("this certified Job does not involve the selected account")
    return job


def _fields(job, identity, action, decision):
    fields = {"job": identity}
    if action == "submit":
        if "meter" in job:
            _object(decision, set(), "certified usage submission")
            evidence = job["meter"]["root"]
        else:
            evidence = _object(decision, {"evidence"}, "worker delivery evidence")["evidence"]
        return {**fields, "spec": job["spec"], "evidence": evidence}
    if action == "review":
        _object(decision, {"verdict", "approve"}, "reviewer decision")
        return {**fields, "spec": job["spec"], "evidence": job["evidence"], **decision}
    if action == "dispute":
        _object(decision, {"challenge"}, "Job challenge evidence")
        return {**fields, **decision}
    _object(decision, set(), "Job acceptance or resolution")
    if action == "accept":
        return {**fields, "spec": job["spec"], "evidence": job["evidence"], "verdict": job["verdict"]}
    if action in ("settle", "cancel", "refund"):
        return fields
    raise LedgerError("unknown certified Job action")


def available(jobs, identity, account, height):
    job = _participant(jobs, identity, account)
    # Only disclose whether a correctly formed decision could pass the certified transition.
    candidate = digest("sovereign-job-action-probe-v1", [identity, job["verdict"]])
    decisions = {"submit": {} if "meter" in job else {"evidence": candidate},
                 "review": {"verdict": candidate, "approve": True}, "dispute": {"challenge": candidate}}
    scratch = {"compute": {"jobs": dict(jobs)}}
    enabled = []
    for action in ACTIONS:
        scratch["compute"]["jobs"][identity] = dict(job)
        values = _fields(job, identity, action, decisions.get(action, {}))
        try:
            native_jobs.apply(scratch, account, "job_" + action, values, height, lambda *_: None)
        except LedgerError:
            continue
        enabled.append(action)
    return enabled


def _row(job, identity, account, actions):
    paid = native_jobs.payable(job) if job["status"] == "settled" else 0
    kind = "metered" if "meter" in job else "milestone" if "milestone" in job else "service"
    return {"id": identity, "kind": kind, "phase": job["status"], "roles": [role for role in ROLES if job[role] == account],
            "expires": str(job["expires"]), "amount": str(job["amount"]), "escrow": str(job["escrow"]),
            "paid": str(paid), "refunded": str(job["amount"] - paid - job["escrow"]),
            "actions": actions, **{field: job[field] for field in (*ROLES, "spec", "evidence", "verdict", "challenge")}}


def page(ledger, account, *, after="", root=None):
    jobs = _jobs(ledger, account)
    current = ledger.state_commitment()
    if type(after) is not str:
        raise LedgerError("certified Job cursor must be a record ID")
    if after:
        native_jobs.job_identifier(after, "certified Job cursor")
        _participant(jobs, after, account)
        if root is None:
            raise LedgerError("continued Job browsing requires its certified root")
    if root is not None and native.commitment(root) != current:
        raise LedgerError("certified Job state changed; open a fresh page")
    matching = (identity for identity, job in sorted(jobs.items()) if identity > after
                and any(job[role] == account for role in ROLES))
    selected = list(islice(matching, PAGE_SIZE + 1))
    rows = [_row(jobs[key], key, account, available(jobs, key, account, ledger.height + 1)) for key in selected[:PAGE_SIZE]]
    return {"chain": ledger.chain_id, "root": current, "height": str(ledger.height), "account": account,
            "next": rows[-1]["id"] if len(selected) > PAGE_SIZE else None, "jobs": rows}


def proof(ledger, account, identity, root):
    jobs = _jobs(ledger, account)
    _participant(jobs, identity, account)
    if ledger.state_commitment() != native.commitment(root):
        raise LedgerError("certified Job state changed before proof export")
    evidence = native_sdk.record_proof(ledger, "jobs", identity)
    native_sdk.verify_record_proof(evidence, root, "jobs", identity)
    return {"chain": ledger.chain_id, "height": str(ledger.height), "tip": ledger.tip,
            "root": root, "job": identity, "proof": evidence}


def prepare(ledger, account, identity, action, root, decision):
    jobs = _jobs(ledger, account)
    if ledger.state_commitment() != native.commitment(root):
        raise LedgerError("certified Job state changed before wallet review")
    job = _participant(jobs, identity, account)
    if action not in ACTIONS:
        raise LedgerError("unknown certified Job action")
    values = _fields(job, identity, action, decision)
    return Workbench._prepare(ledger, account, "job_" + action, values)


def commission(ledger, account, terms):
    _jobs(ledger, account)
    _object(terms, native_jobs.COMMISSION, "exact Job terms")
    return Workbench._prepare(ledger, account, "job_commission", terms)
