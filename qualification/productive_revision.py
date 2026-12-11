"""Local TEST revision gate for a fixed library of invoice screening policies.

The review workset counts distinct invoice IDs, not money or measured savings.
All policy versions are data. The library cannot install code, contact an
external decision maker, activate a native service or authorize spending.
"""

from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3

from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_storage import private_directory
from .productive_cycle_discovery import METHODS, reconcile


BASE = "review-all"
CANDIDATES = ("adjacent-repeat", "all-repeats")
PROFILE = "sovereign.invoice-revision.test.v1"


def pin(document):
    return sha256(canonical(document)).hexdigest()


def _ids(case):
    return {key for key, _ in case["expected"] + case["reported"]}


def _observe(policy, case):
    """Run the screen against the ordered-join and grouped-index oracle."""
    if policy not in (BASE, *CANDIDATES) or set(case) != {"expected", "reported"}:
        raise ValueError("unsupported TEST screening policy or case")
    reference = reconcile(**case, estimates=dict.fromkeys(METHODS, 1))
    expected = dict(case["expected"])
    observed = {}
    repeated = set()
    previous = None
    for key, amount in case["reported"]:
        if key == previous or policy == "all-repeats" and key in observed:
            repeated.add(key)
        observed[key] = amount
        previous = key
    all_ids = _ids(case)
    flagged = all_ids if policy == BASE else repeated | {
        key for key in all_ids if expected.get(key) != observed.get(key)}
    needed = set(reference["discrepancies"])
    return {"method": policy, "input": reference["inputs"], "review_ids": sorted(flagged),
            "missed": sorted(needed - flagged), "review_count": len(flagged),
            "oracle": reference["alternatives"]["ordered-join"]["output"]}


def _pair(policy, case):
    parent = _observe(BASE, case)
    candidate = _observe(policy, case)
    return {"parent": parent, "candidate": candidate,
            "admissible": not candidate["missed"] and candidate["review_count"] < parent["review_count"]}


def _journal(directory):
    path = private_directory(directory, "select a private TEST review directory") / "policy.sqlite3"
    if path.is_symlink():
        raise ValueError("regular review journal required")
    db = sqlite3.connect(path, isolation_level=None)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("CREATE TABLE IF NOT EXISTS evidence(pin TEXT PRIMARY KEY, payload BLOB NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS trials(candidate TEXT PRIMARY KEY, head TEXT NOT NULL)")
        db.execute("BEGIN IMMEDIATE")
        return db
    except BaseException:
        db.close()
        raise


def _store(db, record):
    key = pin(record)
    db.execute("INSERT OR IGNORE INTO evidence VALUES(?,?)", (key, canonical(record)))
    if _load(db, key) != record:
        raise ValueError("evidence mismatch")
    return key


def _load(db, key):
    item = db.execute("SELECT payload FROM evidence WHERE pin=?", (key,)).fetchone()
    if item is None or sha256(item[0]).hexdigest() != key:
        raise ValueError("missing or corrupt immutable evidence")
    return loads(item[0])


def evidence(directory, key):
    """Read back a single immutable TEST document by its retained digest."""
    with closing(_journal(directory)) as db:
        return _load(db, key)


def propose(directory, policy, training, shadow, canary_commitment):
    """Bind the holdout digest before the TEST decision. A failed shadow never advances."""
    if (policy not in CANDIDATES or type(canary_commitment) is not str
            or len(canary_commitment) != 64 or set(canary_commitment) - set("0123456789abcdef")):
        raise ValueError("invalid revision contract")
    train_result = _pair(policy, training)
    shadow_result = _pair(policy, shadow)
    if _ids(training) & _ids(shadow) or canary_commitment in (pin(training), pin(shadow)):
        raise ValueError("overlapping evaluation cases")
    with closing(_journal(directory)) as db:
        manifest = {"profile": PROFILE, "policy": policy, "parent": BASE,
                    "criterion": "zero-missed-and-fewer-review-ids",
                    "screen_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
                    "oracle_sha256": sha256(Path(__file__).with_name("productive_cycle_discovery.py").read_bytes()).hexdigest(),
                    "training": _store(db, training), "shadow": _store(db, shadow),
                    "canary_commitment": canary_commitment,
                    "training_result": _store(db, train_result), "shadow_result": _store(db, shadow_result)}
        candidate = _store(db, manifest)
        passed = all(x["admissible"] for x in (train_result, shadow_result))
        head = _store(db, {"candidate": candidate, "state": "review" if passed else "rejected",
                           "active": BASE, "production_authorized": False})
        db.execute("INSERT OR IGNORE INTO trials VALUES(?,?)", (candidate, head))
        db.commit()
        return {"candidate": candidate, "shadow_receipt": head, "eligible_for_review": passed}


def decide(directory, candidate, shadow_receipt, *, reviewer, accept):
    """Record an explicit local TEST decision. A reviewer label proves no real authority."""
    if type(accept) is not bool or type(reviewer) is not str or not reviewer.startswith("test-reviewer-"):
        raise ValueError("explicit TEST reviewer and decision required")
    with closing(_journal(directory)) as db:
        manifest = _load(db, candidate)
        proposal = _load(db, shadow_receipt)
        if proposal.get("candidate") != candidate or proposal.get("state") != "review":
            raise ValueError("proposal is not eligible for review")
        for stage in ("training", "shadow"):
            row = _pair(manifest["policy"], _load(db, manifest[stage]))
            if not row["admissible"] or row != _load(db, manifest[stage + "_result"]):
                raise ValueError("shadow failure")
        receipt = _store(db, {"candidate": candidate, "previous": shadow_receipt,
                              "state": "accepted-for-canary" if accept else "declined",
                              "reviewer": reviewer, "active": BASE, "production_authorized": False})
        _transition(db, candidate, shadow_receipt, receipt)
        db.commit()
        return receipt


def _transition(db, candidate, previous, successor):
    row = db.execute("SELECT head FROM trials WHERE candidate=?", (candidate,)).fetchone()
    if row is None or row[0] not in (previous, successor):
        raise ValueError("stale or contradictory review")
    db.execute("UPDATE trials SET head=? WHERE candidate=?", (successor, candidate))


def canary(directory, candidate, acceptance, case):
    """Exercise a frozen case in isolation. Roll back before returning any missed result."""
    with closing(_journal(directory)) as db:
        manifest = _load(db, candidate)
        approval = _load(db, acceptance)
        if approval.get("candidate") != candidate or approval.get("state") != "accepted-for-canary":
            raise ValueError("canary requires an exact TEST acceptance")
        if (manifest["screen_sha256"] != sha256(Path(__file__).read_bytes()).hexdigest()
                or manifest["oracle_sha256"] != sha256(Path(__file__).with_name("productive_cycle_discovery.py").read_bytes()).hexdigest()
                or pin(case) != manifest["canary_commitment"]):
            raise ValueError("reviewed implementation or holdout changed")
        result = _pair(manifest["policy"], case)
        if any(_ids(case) & _ids(_load(db, manifest[k])) for k in ("training", "shadow")):
            raise ValueError("holdout overlaps a prior case")
        passed = result["admissible"]
        receipt = {"candidate": candidate, "previous": acceptance, "case": _store(db, case),
                   "comparison": _store(db, result), "state": "canary-passed" if passed else "rolled-back",
                   "returned_workset": result["candidate" if passed else "parent"]["review_ids"],
                   "active": BASE, "production_authorized": False}
        head = _store(db, receipt)
        _transition(db, candidate, acceptance, head)
        db.commit()
        return {**receipt, "receipt": head, "observed": result}


def _sample(prefix, *, separated=False):
    expected = [[prefix + str(i), i * 10] for i in range(8)]
    rows = [*expected, expected[0]] if separated else [expected[0], *expected]
    return {"expected": expected, "reported": rows}


def rehearse(directory):
    """Two local synthetic review exercises. Neither promotes a policy."""
    samples = []
    for index, method in enumerate(CANDIDATES):
        prefix = f"generation-{index}-"
        trial = _sample(prefix + "holdout-", separated=True)
        proposal = propose(directory, method, _sample(prefix + "development-"),
                           _sample(prefix + "shadow-"), pin(trial))
        key = proposal["candidate"]
        shadow = proposal["shadow_receipt"]
        # A resumed rehearsal returns an existing terminal result without another decision.
        with closing(_journal(directory)) as db:
            head = db.execute("SELECT head FROM trials WHERE candidate=?", (key,)).fetchone()[0]
            prior = _load(db, head)
        if prior["state"] in ("rolled-back", "canary-passed"):
            approval = prior["previous"]
        else:
            approval = decide(directory, key, shadow, reviewer="test-reviewer-example", accept=True)
        samples.append(canary(directory, key, approval, trial))
    return {"schema": PROFILE, "network": "TEST", "production_authorized": False,
            "scope": "synthetic local decision rehearsal, no independent reviewer or commercial measurement",
            "trials": samples}
