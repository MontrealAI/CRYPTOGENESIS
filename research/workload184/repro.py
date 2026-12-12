"""Check signed SOVEREIGN TEST traces without running the producer or its signing cache.

Use the shared offer schedule and a separate balance, fee and escrow model.
Clock samples are checked for consistency and summarized. Clocks are unsigned.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from heapq import heapify, heappop
import json
from pathlib import Path

from cryptogenesis import ledger, sdk
from cryptogenesis.codec import MAX_BYTES, canonical, digest as commit, loads
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.unified_network import SUSTAINED_SEAL_FORMAT, verify_certified
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native


ACCOUNTS = {"sponsor", "worker", "reviewer", "arbiter", "alice", "bob", "carol", "dave", "collector"}
FAMILIES = set(ledger.PQ_ONLY_ALGORITHMS)
DEADLINE_NS = 256_000_000_000


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, "duplicate receipt field")
        result[k] = v
    return result


def stats(rows, last_due):
    ordered = sorted(r["final_ns"] - r["due_ns"] for r in rows)
    size = len(ordered)
    late = sum(t > DEADLINE_NS for t in ordered)
    drained = sum(last_due < r["final_ns"] <= r["due_ns"] + DEADLINE_NS for r in rows)
    return {"n": size, "late": late, "within_deadline": size - late, "within_deadline_after_last_due": drained,
            **{f"p{p}_ns": ordered[(size * p + 99) // 100 - 1] for p in (95, 99)}}


def actions(row):
    kind = row["kind"]
    if kind in {"warmup", "local", "hot", "burst"}:
        yield row["actor"], "transfer", {"to": row["to"], "amount": row["amount"]}
        return
    require(kind in {"paid", "refund"} and row["actor"] == "sponsor" and row["amount"] == 20
            and row["to"] == ("worker" if kind == "paid" else "sponsor"), "unknown job path")
    spec = commit("w1-sort-ascending", [row["id"], 20])
    require(spec == row["spec"], "incorrect acceptance criterion")
    job = {"job": row["id"]}
    work = {**job, "spec": row["spec"]}
    yield "sponsor", "job_commission", {**work, "worker": "worker", "reviewer": "reviewer",
                                        "arbiter": "arbiter", "amount": 20, "expires": 10000}
    if kind == "refund":
        yield "worker", "job_cancel", job
        return
    raw = bytes.fromhex(spec.split(":")[0])
    source = [int.from_bytes(raw[i:i+2], "big") for i in range(0, len(raw), 2)]
    heapify(source)
    evidence = commit("w1-delivery", [spec, [heappop(source) for _ in range(len(source))]])
    require(row["evidence"] == evidence and row["verdict"] == commit("w1-accepted", [row["id"], evidence, True]),
            "incorrect work or verdict")
    submitted = {**work, "evidence": row["evidence"]}
    yield "worker", "job_submit", submitted
    accepted = {**submitted, "verdict": row["verdict"]}
    yield "reviewer", "job_review", {**accepted, "approve": True}
    yield "sponsor", "job_accept", accepted
    yield "worker", "job_settle", job


def bind_rows(rows, plan):
    """Require a one-to-one mapping of scheduled offers and signed heights."""
    require(rows and len(rows) == len(plan), "missing or additional offers")
    steps, by_kind, seen = {}, defaultdict(list), set()
    for row, planned in zip(rows, plan, strict=True):
        require(canonical({k: row[k] for k in planned}) == canonical(planned), "schedule mismatch")
        require(row["id"] not in seen, "duplicate offer")
        seen.add(row["id"])
        due, sent, final = (row[k] for k in ("due_ns", "sent_ns", "final_ns"))
        require(all(type(t) is int for t in (due, sent, final)) and 0 <= due <= sent < final,
                "inconsistent timestamps")
        heights = row["heights"]
        require(type(heights) is list and all(type(h) is int and h > 0 for h in heights)
                and sorted(heights) == heights, "invalid height list")
        for height, step in zip(heights, actions(row), strict=True):
            require(height not in steps, "double-counted height")
            steps[height] = step
        by_kind[row["kind"]].append(row)
    require(set(steps) == set(range(1, len(steps) + 1)), "unexpected gap in referenced history")
    last_due = max(r["due_ns"] for r in rows)
    return steps, {k: stats(v, last_due) for k, v in sorted(by_kind.items())}


def check_start(genesis):
    require(genesis["launch_profile"] == ledger.PQ_ONLY_LAUNCH_PROFILE
            and genesis["round_protocol"] == ledger.SUSTAINED_ROUND_PROFILE
            and genesis["native_asset"]["symbol"] == "TEST"
            and len(genesis["validators"]) == 4 and "validator_economics" not in genesis
            and genesis["native_fees"]["collector"] == "collector"
            and genesis["native_fees"]["transfer"] == 2
            and genesis["native_compute"]["profile"] == native.PROFILE
            and genesis["native_compute"]["base_fee"] == 2, "wrong TEST profile")
    balances = {k: v["balance"] for k, v in genesis["accounts"].items()}
    require(balances == dict.fromkeys(ACCOUNTS, 100000), "prefunding mismatch")
    policies = [v["policy"] for v in genesis["accounts"].values()] + list(genesis["validators"].values())
    require(all(set(p["keys"]) == FAMILIES and p["threshold"] == 2 for p in policies),
            "dual-family policy mismatch")
    return balances


def check_step(chain, seal, step, balances, jobs):
    actor, op, data = step
    block = seal["native_block"]
    (tx,) = block["body"]["transactions"]
    signed = tx["body"]
    kind = "transfer" if op == "transfer" else "compute"
    payload = {**data, "fee": 2} if kind == "transfer" else {"action": op, "input": data, "fee": 2}
    require(seal["format"] == SUSTAINED_SEAL_FORMAT and chain.quorum == 3
            and set(tx["signatures"]) == FAMILIES and len(block["certificate"]) >= 3
            and all(set(sigs) == FAMILIES for sigs in block["certificate"].values()),
            "wrong signature route or quorum")
    require(signed["actor"] == actor and signed["kind"] == kind
            and canonical(signed["payload"]) == canonical(payload), "unexpected signed action")
    chain = verify_certified(chain, seal)
    balances[actor] -= 2
    balances["collector"] += 2
    if kind == "transfer":
        balances[actor] -= data["amount"]
        balances[data["to"]] += data["amount"]
    else:
        job = data["job"]
        if op == "job_commission":
            require(job not in jobs, "duplicate escrow")
            balances[actor] -= data["amount"]
            jobs[job] = {**{k: v for k, v in data.items() if k != "job"}, "sponsor": actor,
                         "escrow": data["amount"], "status": "open", "reason": None,
                         "evidence": None, "verdict": None, "challenge": None}
        elif op == "job_submit":
            jobs[job].update(status="submitted", evidence=data["evidence"])
        elif op == "job_review":
            jobs[job].update(status="approved", verdict=data["verdict"])
        elif op == "job_accept":
            jobs[job].update(status="accepted")
        elif op == "job_settle":
            balances["worker"] += jobs[job]["escrow"]
            jobs[job].update(status="settled", escrow=0, reason="accepted")
        elif op == "job_cancel":
            balances["sponsor"] += jobs[job]["escrow"]
            jobs[job].update(status="refunded", escrow=0, reason="worker-cancelled")
    state = chain.state
    require({k: v["balance"] for k, v in state["accounts"].items()} == balances, "account delta mismatch")
    require(state["compute"]["jobs"] == jobs, "job record or escrow mismatch")
    require(sum(balances.values()) + sum(v["escrow"] for v in jobs.values()) == 900000,
            "TEST supply mismatch")
    return chain


def verify(root):
    if __package__:
        from .plan import schedule
    else:
        from plan import schedule
    root = Path(root)
    raw = (root / "receipt.json").read_bytes()
    receipt = json.loads(raw, object_pairs_hook=unique)
    seed = receipt["seed"]
    steps, latency = bind_rows(receipt["rows"], schedule(seed))
    genesis_bytes = (root / "genesis.json").read_bytes()
    genesis = loads(genesis_bytes)
    balances, jobs = check_start(genesis), {}
    chain = StandardNativeLedger(genesis, OpenSSLCrypto())
    digest = sha256()
    with (root / "seals.jsonl").open("rb") as reader:
        for height in range(1, len(steps) + 1):
            frame = reader.readline(MAX_BYTES + 2)
            require(frame.endswith(b"\n") and len(frame) <= MAX_BYTES + 1, "short or oversized history")
            digest.update(frame)
            chain = check_step(chain, loads(frame[:-1]), steps[height], balances, jobs)
            require(chain.height == height, "height mismatch")
        require(reader.read(1) == b"", "unclaimed signed history")
    require(chain.tip == receipt["tip"], "terminal tip mismatch")
    require(sdk.native_supply(chain)["job_escrow"] == "0", "unresolved escrow")
    return {"seed": seed, "tip": chain.tip, "height": chain.height, "state_root": chain.state_commitment(),
            "balances": balances, "escrow": 0, "latency": latency,
            "sha256": {"genesis.json": sha256(genesis_bytes).hexdigest(), "seals.jsonl": digest.hexdigest(),
                       "receipt.json": sha256(raw).hexdigest()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    print(json.dumps([verify(path) for path in args.runs], sort_keys=True, indent=2))
