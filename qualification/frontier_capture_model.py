"""Explore the Native Jobs settlement slice and measure a local transactional baseline."""

from argparse import ArgumentParser
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import sqlite3
from statistics import median
from threading import Barrier
from time import perf_counter_ns

from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError
from sovereign_compute import native_jobs


SPONSOR = "sponsor"
WORKER = "worker"
REVIEWER = "reviewer"
ARBITER = "arbiter"
ACTORS = (SPONSOR, WORKER, REVIEWER, ARBITER, "outsider")
JOB = "capture-milestone"
OPENING = 13
REWARD = 5
EXPIRY = 4
SPEC, ALTERNATE_SPEC = (digest("capture-model-spec-v1", i) for i in range(2))
EVIDENCE = tuple(digest("capture-model-evidence-v1", i) for i in range(2))
VERDICTS = tuple(digest("capture-model-verdict-v1", i) for i in range(2))
CHALLENGE = digest("capture-model-challenge-v1", 0)
TERMINAL = {"settled", "refunded"}
UNRESOLVED = {"open", "submitted", "approved", "rejected", "disputed"}
PIN = re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


@dataclass(frozen=True)
class Award:
    """A single fixed award whose participant IDs are supplied by the fixture."""

    spec: str
    amount: int
    escrow: int
    expires: int
    status: str = "open"
    evidence: str | None = None
    verdict: str | None = None
    challenge: str | None = None
    reason: str | None = None


@dataclass(frozen=True)
class State:
    sponsor: int = OPENING
    worker: int = 0
    job: Award | None = None


@dataclass(frozen=True)
class Intent:
    action: str
    actor: str
    data: dict


def commission(amount=REWARD, spec=SPEC):
    return {"job": JOB, "worker": WORKER, "reviewer": REVIEWER, "arbiter": ARBITER,
            "spec": spec, "amount": amount, "expires": EXPIRY}


def commands():
    """Enumerate the economic choices and representative credential and pin substitutions."""
    entries = [
        ("commission", commission()),
        ("commission", commission(OPENING + 1)),
        ("commission", commission(0)),
        ("commission", commission(spec="invalid")),
        ("dispute", {"job": JOB, "challenge": CHALLENGE}),
        *((verb, {"job": JOB}) for verb in ("settle", "refund", "cancel")),
    ]
    for spec, evidence in product((SPEC, ALTERNATE_SPEC), EVIDENCE):
        pins = {"job": JOB, "spec": spec, "evidence": evidence}
        entries.append(("submit", pins))
        for verdict in VERDICTS:
            decision = {**pins, "verdict": verdict}
            entries.append(("accept", decision))
            entries.extend(("review", {**decision, "approve": approve}) for approve in (False, True, 1))
    return tuple(Intent(action, actor, data) for actor in ACTORS for action, data in entries)


def transition(state, height, intent):
    """Independent economic transition relation. A missing successor means refusal."""
    action, actor, data = intent.action, intent.actor, intent.data
    job = state.job
    if action == "commission":
        amount, expiry = data["amount"], data["expires"]
        if (job is None and actor == SPONSOR and 0 < amount <= state.sponsor
                and height + 3 <= expiry and PIN.fullmatch(data["spec"])):
            return State(state.sponsor - amount, state.worker, Award(data["spec"], amount, amount, expiry))
        return None
    if job is None or job.status in TERMINAL:
        return None

    if action == "settle" and actor in (SPONSOR, WORKER) and job.status == "accepted":
        return State(state.sponsor, state.worker + job.escrow,
                     replace(job, escrow=0, status="settled", reason="accepted"))
    if ((action == "cancel" and actor == WORKER and job.status == "open")
            or (action == "refund" and actor in (SPONSOR, WORKER)
                and height > job.expires and job.status in UNRESOLVED)):
        reason = "expired" if action == "refund" else "worker-cancelled"
        return State(state.sponsor + job.escrow, state.worker,
                     replace(job, escrow=0, status="refunded", reason=reason))
    if height > job.expires:
        return None
    if action == "dispute":
        if (actor in (SPONSOR, WORKER) and job.status in {"submitted", "approved", "rejected"}
                and height < job.expires and job.challenge is None):
            return replace(state, job=replace(job, status="disputed", challenge=data["challenge"]))
        return None
    if data.get("spec") != job.spec:
        return None
    if action == "submit" and actor == WORKER and job.status == "open":
        return replace(state, job=replace(job, status="submitted", evidence=data["evidence"]))
    if data.get("evidence") != job.evidence:
        return None
    if action == "review":
        required = {"submitted": REVIEWER, "disputed": ARBITER}.get(job.status)
        if required == actor and type(data["approve"]) is bool and data["verdict"] != job.verdict:
            phase = "approved" if data["approve"] else "rejected"
            return replace(state, job=replace(job, status=phase, verdict=data["verdict"]))
    if (action == "accept" and actor == SPONSOR and job.status == "approved"
            and data["verdict"] == job.verdict):
        return replace(state, job=replace(job, status="accepted"))
    return None


def native_state(state):
    accounts = {actor: {"balance": 0} for actor in ACTORS}
    accounts[SPONSOR]["balance"] = state.sponsor
    accounts[WORKER]["balance"] = state.worker
    jobs = {}
    if state.job is not None:
        jobs[JOB] = {**asdict(state.job), "sponsor": SPONSOR, "worker": WORKER,
                     "reviewer": REVIEWER, "arbiter": ARBITER}
    return {"accounts": accounts, "compute": {"jobs": jobs}}


def apply_native(ledger_state, height, intent):
    def credit(actor, amount):
        ledger_state["accounts"][actor]["balance"] += amount

    native_jobs.apply(ledger_state, intent.actor, "job_" + intent.action, intent.data, height, credit)


def native_transition(state, height, intent):
    # The surrounding ledger stages candidate state. An exception discards the candidate map.
    candidate = native_state(state)
    try:
        apply_native(candidate, height, intent)
    except LedgerError:
        return None
    row = candidate["compute"]["jobs"].get(JOB)
    award = Award(**{name: row[name] for name in Award.__dataclass_fields__}) if row is not None else None
    return State(candidate["accounts"][SPONSOR]["balance"], candidate["accounts"][WORKER]["balance"], award)


def assert_invariants(state):
    job = state.job
    assert state.sponsor >= 0 and state.worker >= 0, "no liquid overdraft"
    assert state.sponsor + state.worker + (job.escrow if job else 0) == OPENING, "conserved fixture principal"
    if job is not None:
        assert state.worker == (job.amount if job.status == "settled" else 0), "only one authorized payout"
        assert job.escrow == (0 if job.status in TERMINAL else job.amount), "all live awards remain backed"


def explore():
    """Exhaust all reachable abstract states and compare every candidate with Native Jobs."""
    initial = (1, State())
    pending = deque([initial])
    visited = {initial}
    intents = commands()
    phases, coverage = Counter(), Counter()
    allowed = 0
    while pending:
        height, state = pending.popleft()
        phase = state.job.status if state.job else "unfunded"
        phases[phase] += 1
        assert_invariants(state)
        successors = []
        if height <= EXPIRY:
            successors.append((height + 1, state))
        for intent in intents:
            expected = transition(state, height, intent)
            observed = native_transition(state, height, intent)
            assert observed == expected, (height, state, intent, expected, observed)
            if expected is None:
                continue
            assert phase not in TERMINAL, "terminal resolution is unique"
            assert_invariants(expected)
            job = expected.job
            assert job is not None
            if state.job is not None:
                previous = state.job
                assert (job.spec, job.amount, job.expires) == (previous.spec, previous.amount, previous.expires)
            allowed += 1
            coverage[f"{phase}/{intent.action}/{job.status}"] += 1
            if height == EXPIRY and intent.action in ("submit", "review", "accept"):
                coverage["inclusive-deadline/" + intent.action] += 1
            if height > EXPIRY and intent.action == "settle":
                coverage["acceptance-survives-expiry"] += 1
            successors.append((height, expected))
        for point in successors:
            if point not in visited:
                visited.add(point)
                pending.append(point)

    for required in ("inclusive-deadline/submit", "inclusive-deadline/review", "inclusive-deadline/accept",
                     "acceptance-survives-expiry", "rejected/dispute/disputed", "disputed/review/approved",
                     "open/cancel/refunded"):
        assert coverage[required] > 0, required
    comparisons = len(visited) * len(intents)
    return {"states": len(visited), "candidate_transitions": comparisons, "permitted": allowed,
            "refused": comparisons - allowed, "phase_states": dict(phases), "coverage": dict(coverage)}


def counterexamples():
    """Keep two limitations visible even when the bounded transition check succeeds."""
    shared = native_state(State())
    identities = ("capture-slot-one", "separate-native-id")
    terms = {"spec": SPEC, "evidence": EVIDENCE[0], "verdict": VERDICTS[0]}
    for job in identities:
        apply_native(shared, 1, Intent("commission", SPONSOR, {**commission(), "job": job}))
        apply_native(shared, 2, Intent("submit", WORKER, {"job": job, "spec": SPEC, "evidence": EVIDENCE[0]}))
        apply_native(shared, 2, Intent("review", REVIEWER, {"job": job, **terms, "approve": True}))
        apply_native(shared, 3, Intent("accept", SPONSOR, {"job": job, **terms}))
        apply_native(shared, 3, Intent("settle", WORKER, {"job": job}))
    assert shared["accounts"][WORKER]["balance"] == 2 * REWARD
    assert sum(row["balance"] for row in shared["accounts"].values()) == OPENING

    # The same valid trace remains valid when its four distinct account keys share administrative control.
    control = dict.fromkeys((SPONSOR, WORKER, REVIEWER, ARBITER), "one-operator")
    assert len(control) == 4 and len(set(control.values())) == 1
    return {"same_spec_under_two_native_job_ids": {"settled": len(identities), "total_payout": 2 * REWARD,
                                                    "conserved": OPENING},
            "distinct_keys_can_share_control": {"keys": len(control), "administrators": len(set(control.values()))}}


def apportion(total, shares):
    """Prospective integer allocation model for separately funded contributor obligations."""
    shares = tuple(shares)
    principals = [principal for principal, _ in shares]
    if (type(total) is not int or total < 0 or not shares
            or any(type(principal) is not str or not principal for principal in principals)
            or len(principals) != len(set(principals))
            or any(type(weight) is not int or weight <= 0 for _, weight in shares)):
        raise ValueError("allocation requires conserved principal and distinct positive shares")
    weight_sum = sum(weight for _, weight in shares)
    divisions = {principal: divmod(total * weight, weight_sum) for principal, weight in shares}
    amounts = {principal: amount for principal, (amount, _) in divisions.items()}
    remaining = total - sum(amounts.values())
    remainders = sorted(divisions, key=lambda principal: (-divisions[principal][1], principal))
    for principal in remainders[:remaining]:
        amounts[principal] += 1
    return amounts


def check_allocations():
    cases = 0
    for participants in range(1, 4):
        names = tuple(f"contributor-{i}" for i in range(participants))
        for weights in product(range(1, 5), repeat=participants):
            shares = tuple(zip(names, weights, strict=True))
            denominator = sum(weights)
            for principal in range(30):
                amounts = apportion(principal, shares)
                assert sum(amounts.values()) == principal
                assert all(abs(amounts[name] * denominator - principal * weight) < denominator
                           for name, weight in shares)
                assert amounts == apportion(principal, shares[::-1]), "allocation is independent of input order"
                cases += 1
    original = apportion(2, (("controlled-1", 2), ("independent", 1)))
    fragmented = apportion(2, (("controlled-1", 1), ("controlled-2", 1), ("independent", 1)))
    assert original["independent"] == 1 and fragmented["independent"] == 0
    return {"cases": cases, "method": "largest-remainder then lexical contributor ID",
            "identity_fragmentation_counterexample": {"original": original, "fragmented": fragmented},
            "scope": "prospective integer split only, with no runtime fee or payment authority"}


CREATE_STORE = """
PRAGMA journal_mode=WAL;
CREATE TABLE account (
    principal TEXT PRIMARY KEY,
    balance INTEGER NOT NULL CHECK (balance >= 0)
) STRICT;
CREATE TABLE obligation (
    identity TEXT PRIMARY KEY,
    sponsor TEXT NOT NULL REFERENCES account(principal),
    worker TEXT NOT NULL REFERENCES account(principal),
    amount INTEGER NOT NULL CHECK (amount > 0),
    escrow INTEGER NOT NULL CHECK (escrow = 0 OR escrow = amount)
) STRICT;
CREATE TABLE payment (
    request TEXT PRIMARY KEY,
    obligation TEXT NOT NULL UNIQUE REFERENCES obligation(identity),
    principal TEXT NOT NULL REFERENCES account(principal),
    amount INTEGER NOT NULL CHECK (amount > 0)
) STRICT;
"""


def connect(path):
    db = sqlite3.connect(path, timeout=3)
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA synchronous=FULL")
    return db


def initialize(path, count):
    if path.exists() or path.is_symlink():
        raise ValueError("select a new comparison database")
    with closing(connect(path)) as db:
        db.executescript(CREATE_STORE)
        assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        assert db.execute("PRAGMA synchronous").fetchone() == (2,)
        with db:
            db.executemany("INSERT INTO account VALUES (?, 0)", ((SPONSOR,), (WORKER,), ("outsider",)))
            db.executemany("INSERT INTO obligation VALUES (?, ?, ?, ?, ?)",
                           ((str(i), SPONSOR, WORKER, REWARD, REWARD) for i in range(count)))


def settle(db, request, identity, principal, *, interrupt=False):
    """Strong single-authority baseline. The caller supplies an already authenticated principal."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT obligation, principal FROM payment WHERE request = ?", (request,)).fetchone()
        if prior is not None:
            return "replay" if prior == (identity, principal) else "request-conflict"
        row = db.execute("SELECT sponsor, worker, amount, escrow FROM obligation WHERE identity = ?",
                         (identity,)).fetchone()
        if row is None or principal not in row[:2] or row[2] != row[3]:
            return "refused"
        _, worker, amount, _ = row
        db.execute("UPDATE obligation SET escrow = 0 WHERE identity = ?", (identity,))
        if interrupt:
            raise RuntimeError("simulated interruption before the transfer")
        db.execute("INSERT INTO payment VALUES (?, ?, ?, ?)", (request, identity, principal, amount))
        db.execute("UPDATE account SET balance = balance + ? WHERE principal = ?", (amount, worker))
        return "settled"


def audited_totals(db):
    liquid = db.execute("SELECT SUM(balance) FROM account").fetchone()[0]
    reserved = db.execute("SELECT SUM(escrow) FROM obligation").fetchone()[0]
    paid, count = db.execute("SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM payment").fetchone()
    return {"liquid": liquid, "reserved": reserved, "paid": paid, "payments": count}


def check_race(path):
    initialize(path, 1)
    with closing(connect(path)) as db:
        try:
            settle(db, "original", "0", WORKER, interrupt=True)
        except RuntimeError:
            pass
        else:
            raise AssertionError("interruption did not reach the transaction boundary")
    with closing(connect(path)) as db:
        assert audited_totals(db) == {"liquid": 0, "reserved": REWARD, "paid": 0, "payments": 0}
        assert settle(db, "outsider", "0", "outsider") == "refused"

    ready = Barrier(2, timeout=5)

    def contender(request):
        with closing(connect(path)) as db:
            ready.wait()
            return request, settle(db, request, "0", WORKER)

    with ThreadPoolExecutor(max_workers=2) as workers:
        outcomes = dict(workers.map(contender, ("first", "second")))
    assert sorted(outcomes.values()) == ["refused", "settled"]
    winner = next(request for request, outcome in outcomes.items() if outcome == "settled")
    with closing(connect(path)) as db:
        assert settle(db, winner, "0", WORKER) == "replay"
        assert settle(db, winner, "0", SPONSOR) == "request-conflict"
        assert audited_totals(db) == {"liquid": REWARD, "reserved": 0, "paid": REWARD, "payments": 1}
    return {"concurrent_decisions": sorted(outcomes.values()), "interruption_rolled_back": True,
            "reopened": True, "exact_retry": "replay", "changed_retry": "request-conflict"}


def measure(path, count):
    initialize(path, count)
    elapsed = []
    with closing(connect(path)) as db:
        for i in range(count):
            before = perf_counter_ns()
            result = settle(db, "signed-intent-" + str(i), str(i), WORKER)
            elapsed.append(perf_counter_ns() - before)
            assert result == "settled"
        assert audited_totals(db) == {"liquid": count * REWARD, "reserved": 0, "paid": count * REWARD,
                                      "payments": count}
        # Checkpoint the WAL before file sizing. The settlements above already committed individually.
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    with closing(connect(path)) as db:
        assert audited_totals(db)["payments"] == count
    rank = (95 * count + 99) // 100 - 1
    return {"settlements": count, "median_microseconds": median(elapsed) / 1_000,
            "p95_microseconds": sorted(elapsed)[rank] / 1_000,
            "total_milliseconds": sum(elapsed) / 1_000_000, "checkpointed_bytes": path.stat().st_size}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite-directory", type=Path, help="new directory for a local WAL/FULL comparison")
    args = parser.parse_args()
    if not __debug__:
        parser.error("qualification requires Python assertions enabled")
    report = {"schema": "sovereign.frontier-capture-settlement-model.v1", "reachable_slice": explore(),
              "counterexamples": counterexamples(), "allocation": check_allocations(),
              "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
              "native_jobs_sha256": sha256(Path(native_jobs.__file__).read_bytes()).hexdigest()}
    if args.sqlite_directory:
        args.sqlite_directory.mkdir()
        profiles = (32, 256, 1024)
        observations = {count: [] for count in profiles}
        for repeat in range(5):
            for count in profiles[repeat % 3:] + profiles[:repeat % 3]:
                path = args.sqlite_directory / f"settlement-{count}-{repeat}.db"
                observations[count].append(measure(path, count))
        cohorts = [{"settlements_per_run": count,
                    "median_of_run_medians_microseconds": median(r["median_microseconds"] for r in results),
                    "median_of_run_p95_microseconds": median(r["p95_microseconds"] for r in results),
                    "runs": results} for count, results in observations.items()]
        report["sqlite"] = {"version": sqlite3.sqlite_version, "journal": "WAL", "synchronous": "FULL",
                            "recovery_and_race": check_race(args.sqlite_directory / "race.db"),
                            "measurements": cohorts}
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
