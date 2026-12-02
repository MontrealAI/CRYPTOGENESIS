"""Separately funded native contribution escrow on a parameterized valueless chain."""

from base64 import b32encode
from hashlib import sha256

from . import monetary_constitution, omega_reserve
from .codec import digest
from .ledger import LedgerError, _identifier, _integer, _object

FIELD = "contribution_pool"
PROFILE = "replenishable-native-contributions-valueless-v1"
FUND = "fund_contributions"
REFUND = "refund_sponsored_work"
SOURCES = ("treasury", "voluntary", "commercial")
JOB_PREFIX = "pool."


def job_id(work_order):
    identity = _identifier(work_order, "original contribution order")
    key = sha256(b"SOV/sponsored-native-job/v1\0" + identity.encode("ascii")).digest()
    return JOB_PREFIX + b32encode(key).decode("ascii").lower().rstrip("=")


def configure(genesis, state):
    from . import commission_archive

    cfg = _object(genesis[FIELD], {"profile", "account"}, "contribution pool policy")
    pool = _identifier(cfg["account"], "contribution pool custody")
    if (cfg["profile"] != PROFILE or "monetary_constitution" not in genesis
            or genesis.get(commission_archive.FIELD) != commission_archive.PROFILE
            or pool not in state["accounts"] or state["accounts"][pool]["balance"] != 0
            or pool == genesis.get("native_fees", {}).get("collector")
            or pool in state.get("validator_payees", {}).values()):
        raise LedgerError("contribution pool requires separate zero-balance custody and the valueless archive")
    separate_roles(genesis, state)
    state[FIELD] = {"funded": dict.fromkeys(SOURCES, "0"), "paid": "0", "sale_assignments": {}}


def separate_roles(genesis, state):
    cfg = genesis["monetary_constitution"]
    omega_reserve._separate(genesis["omega_reserve"], [*monetary_constitution.allocated_roles(genesis),
        *cfg["time_attestors"], *genesis["omega_reserve"]["reviewers"], *state["governors"]],
        state["omega_reserve"]["governor_successors"])


def _counter(value):
    if type(value) is not str or not value.isascii() or not value.isdecimal() or str(int(value)) != value:
        raise LedgerError("invalid exact contribution pool counter")
    return int(value)


def _increase(values, key, amount):
    values[key] = str(_counter(values[key]) + amount)


def fund(ledger, state, item, height):
    from sovereign_compute import omega_capital, omega_commerce

    if FIELD not in state:
        raise LedgerError("genesis did not authorize a replenishable contribution pool")
    body = item["body"]
    source = body["payload"].get("source")
    if source not in ("voluntary", "commercial") or item["proof"]:
        raise LedgerError("only the contributing account may authorize this funding route")
    fields = {"source", "amount", "parent"} | ({"receipt"} if source == "commercial" else set())
    data = _object(body["payload"], fields, "purpose-bound pool contribution")
    if data["parent"] != ledger.tip:
        raise LedgerError("pool funding requires its signed certified parent")
    payer = body["actor"]
    amount = _integer(data["amount"], 1, state["accounts"][payer]["balance"], "funded contribution")
    if source == "commercial":
        sale_id = data["receipt"]
        if type(sale_id) is not str:
            raise LedgerError("commercial contribution requires a prior native purchase receipt")
        compute = state.get("compute", {})
        receipt = compute.get("receipts", {}).get(sale_id, {})
        sale = receipt.get("capital_sale")
        if (not sale or receipt.get("action") != omega_commerce.BUY or receipt.get("status") != "committed"
                or sale["seller"] != payer or receipt["height"] >= height
                or sale_id in state[FIELD]["sale_assignments"] or omega_capital.job_id(sale_id) in compute["jobs"]):
            raise LedgerError("commercial contribution requires unassigned realized native seller proceeds")
        enrollments = ledger._genesis["omega_reserve"]["affiliations"]
        owners = monetary_constitution.allocated_roles(ledger._genesis)
        if payer in owners or sale["buyer"] in owners or enrollments.get(payer, payer) == enrollments.get(sale["buyer"], sale["buyer"]):
            raise LedgerError("related or designated accounts cannot contribute commercial proceeds")
        seller_fee = receipt["fee"] if receipt["capital_fee"]["payer"] == payer else 0
        if amount > sale["gross"] - seller_fee:
            raise LedgerError("contribution exceeds proceeds after seller-paid purchase fee")
        state[FIELD]["sale_assignments"][sale_id] = amount
    pool = ledger._genesis[FIELD]["account"]
    state["accounts"][payer]["balance"] -= amount
    state["accounts"][pool]["balance"] += amount
    _increase(state[FIELD]["funded"], source, amount)


def available(genesis, state, payload, height):
    if (FIELD not in state or "compute" not in state or payload["funding"] != "sponsored"):
        raise LedgerError("sponsored orders require the separately funded native Jobs profile")
    pool = genesis[FIELD]["account"]
    if payload["amount"] > state["accounts"][pool]["balance"]:
        raise LedgerError("sponsored commission exceeds actual unencumbered pool balance")
    omega_reserve._separate(genesis["omega_reserve"], [pool, payload["payee"], payload["beneficiary"]])
    _integer(payload["deadline"], height + 3, height + 100_000, "native Job escrow deadline")


def escrow(ledger, state, item, height):
    from sovereign_compute import native_jobs

    body = item["body"]
    terms = body["payload"]
    pool = ledger._genesis[FIELD]["account"]
    reviewers = ledger._genesis["omega_reserve"]["reviewers"]
    omega_reserve._separate(ledger._genesis["omega_reserve"], [pool, terms["payee"], terms["beneficiary"],
        reviewers[0], reviewers[-1], *item["approvals"]], state["omega_reserve"]["governor_successors"])
    # Closed escrows have no outstanding duties. Their complete signed state
    # remains replayable at the original certificate, with permanent award deduplication.
    jobs = state["compute"]["jobs"]
    for previous in [k for k, job in jobs.items() if job["sponsor"] == pool and job["status"] in ("settled", "refunded")]:
        del jobs[previous]
    identity = job_id(terms["job"])
    native_jobs._commission(state, pool, identity, {"job": identity, "worker": terms["payee"],
        "reviewer": reviewers[0], "arbiter": reviewers[-1], "amount": terms["amount"], "expires": terms["deadline"],
        "spec": digest("sov-sponsored-criteria-v1", terms["criteria"])}, height, sponsored=True)


def settle(ledger, state, item, order, height):
    from sovereign_compute import native_jobs

    data = item["body"]["payload"]
    identity = job_id(data["job"])
    job = state["compute"]["jobs"][identity]
    endorsers = item["proof"]["reviewers"]
    if job["status"] != "open" or job["escrow"] != order["amount"]:
        raise LedgerError("sponsored award requires the full open native Job escrow")
    if job["reviewer"] not in endorsers and job["arbiter"] not in endorsers:
        raise LedgerError("sponsored award requires an enrolled Job reviewer or appellate arbiter endorsement")
    facts = {"job": identity, "spec": job["spec"], "evidence": digest("sov-sponsored-evidence-v1", data["evidence"])}
    verdict = {**facts, "verdict": digest("sov-sponsored-acceptance-v1", data)}

    def credit(name, amount):
        state["accounts"][name]["balance"] += amount

    # The claim supplies worker, beneficiary and enrolled reviewer signatures under
    # the same parent. The pool custodian authorized this release rule at commissioning.
    native_jobs.apply(state, job["worker"], "job_submit", facts, height, credit)
    reviewer = job["reviewer"]
    if reviewer not in endorsers:
        reviewer = job["arbiter"]
        challenge = digest("sov-sponsored-referred-claim-v1", data)
        native_jobs.apply(state, job["worker"], "job_dispute", {"job": identity, "challenge": challenge}, height, credit)
    native_jobs.apply(state, reviewer, "job_review", {**verdict, "approve": True}, height, credit)
    native_jobs.apply(state, job["sponsor"], "job_accept", verdict, height, credit)
    native_jobs.apply(state, job["worker"], "job_settle", {"job": identity}, height, credit)
    _increase(state[FIELD], "paid", order["amount"])


def refund(ledger, state, item, height):
    from sovereign_compute import native_jobs

    if FIELD not in state or item["proof"]:
        raise LedgerError("only an opted-in expired sponsored native escrow may refund")
    data = _object(item["body"]["payload"], {"job"}, "sponsored refund")
    identity = job_id(data["job"])
    pool = ledger._genesis[FIELD]["account"]
    job = state.get("compute", {}).get("jobs", {}).get(identity)
    if not job or job["sponsor"] != pool or height <= job["expires"]:
        raise LedgerError("sponsored refund requires an expired pool Job")
    def credit(name, amount):
        state["accounts"][name]["balance"] += amount
    native_jobs.apply(state, pool, "job_refund", {"job": identity}, height, credit)


def after(genesis, state, body):
    book = state[FIELD]
    pool = genesis[FIELD]["account"]
    if body["kind"] == "treasury_disbursement" and body["payload"]["recipient"] == pool:
        _increase(book["funded"], "treasury", body["payload"]["amount"])
    receipts = state.get("compute", {}).get("receipts", {})
    # A retired native receipt can no longer authorize any capital or funding action.
    book["sale_assignments"] = {k: v for k, v in book["sale_assignments"].items() if k in receipts}
    validate_snapshot(genesis, state)


def validate_snapshot(genesis, state):
    if FIELD not in genesis:
        return
    separate_roles(genesis, state)
    pool = genesis[FIELD]["account"]
    book = _object(state[FIELD], {"funded", "paid", "sale_assignments"}, "replenishable contribution accounting")
    funded = _object(book["funded"], set(SOURCES), "distinct pool funding sources")
    receipts = state.get("compute", {}).get("receipts", {})
    jobs = state.get("compute", {}).get("jobs", {})
    from sovereign_compute import omega_capital, omega_commerce
    for key, amount in _object(book["sale_assignments"], label="allocated native sale receipts").items():
        receipt = receipts.get(key, {})
        sale = receipt.get("capital_sale")
        if (not sale or receipt.get("action") != omega_commerce.BUY or receipt.get("status") != "committed"
                or omega_capital.job_id(key) in jobs):
            raise LedgerError("pool assignment requires an exclusive committed native sale")
        fee = receipt["fee"] if receipt["capital_fee"]["payer"] == sale["seller"] else 0
        _integer(amount, 1, sale["gross"] - fee, "allocated native proceeds")
    if any(identity.startswith(JOB_PREFIX) != (job["sponsor"] == pool) for identity, job in jobs.items()):
        raise LedgerError("sponsored Job namespace disagrees with native custody")
    held = sum(job["escrow"] for job in jobs.values() if job["sponsor"] == pool)
    if pool in state.get("validator_payees", {}).values():
        raise LedgerError("contribution pool cannot collect validator compensation")
    if sum(map(_counter, funded.values())) != state["accounts"][pool]["balance"] + held + _counter(book["paid"]):
        raise LedgerError("contribution pool sources differ from liquid funds, native escrow and paid awards")
