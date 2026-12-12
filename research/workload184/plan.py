"""One prospective TEST workload. Pure, deterministic, no RPC."""
from __future__ import annotations
from cryptogenesis.codec import digest
from collections import Counter

SEEDS = ("w1a9", "w1b7", "w1c5", "w1d3")
ROLES = ("sponsor", "worker", "reviewer", "arbiter", "alice", "bob", "carol", "dave")
NS = 1_000_000_000


def schedule(seed):
    if seed not in SEEDS:
        raise ValueError("unregistered W1 seed")
    rows = []
    for kind, count, start, step in (("warmup", 2, 0, 1), ("local", 12, 2, 1),
                                     ("hot", 12, 14, 1), ("burst", 8, 26, 0)):
        for i in range(count):
            name = f"{seed}-{kind}-{i}"
            val = int(digest("w1-transfer", name)[:12], 16)
            rows.append(dict(id=name, kind=kind, actor=ROLES[4+i%2],
                             to=ROLES[6 if kind == "hot" else 6+(i//2)%2],
                             amount=1+val%37, due_ns=(start+step*i)*NS))
    for kind, start in (("paid", 34), ("refund", 48)):
        name = f"{seed}-{kind}"
        spec = digest("w1-sort-ascending", [name, 20])
        # Identical deterministic delivery. Approval requires an exact sorted permutation.
        source = [int(spec[i:i+4], 16) for i in range(0, 96, 4)]
        result = sorted(source)
        evidence = digest("w1-delivery", [spec, result])
        if Counter(result) != Counter(source) or any(a > b for a,b in zip(result, result[1:])):
            raise ValueError("off-chain acceptance failed")
        verdict = digest("w1-accepted", [name, evidence, True])
        rows.append(dict(id=name, kind=kind, actor="sponsor", amount=20, due_ns=start*NS,
                         to="worker" if kind == "paid" else "sponsor",
                         spec=spec, evidence=evidence, verdict=verdict))
    return rows


def native_actions(row):
    if row["kind"] not in ("paid", "refund"):
        return [(row["actor"], "transfer", dict(to=row["to"], amount=row["amount"]))]
    short = dict(job=row["id"])
    data = dict(**short, spec=row["spec"], worker="worker", reviewer="reviewer",
                arbiter="arbiter", expires=10000, amount=row["amount"])
    steps = [("sponsor", "job_commission", data)]
    if row["kind"] == "refund":
        return steps + [("worker", "job_cancel", short)]
    work = dict(**short, spec=row["spec"], evidence=row["evidence"])
    accepted = dict(**work, verdict=row["verdict"])
    return steps + [("worker", "job_submit", work), ("reviewer", "job_review", dict(**accepted, approve=True)),
                    ("sponsor", "job_accept", accepted), ("worker", "job_settle", short)]


def deliver(row):
    """Perform the declared off-chain task only after funding, then validate pins."""
    from time import monotonic_ns
    start = monotonic_ns()
    source = [int(row["spec"][i:i+4], 16) for i in range(0, 96, 4)]
    result = sorted(source)
    if Counter(result) != Counter(source) or any(a > b for a, b in zip(result, result[1:])):
        raise ValueError("invalid delivery")
    evidence = digest("w1-delivery", [row["spec"], result])
    verdict = digest("w1-accepted", [row["id"], evidence, True])
    if evidence != row["evidence"] or verdict != row["verdict"]:
        raise ValueError("work commitment mismatch")
    return monotonic_ns() - start
