"""Keyless cross-check from independent origin and tip. Native replay verifies PQ signatures."""
from hashlib import sha256, sha384, sha3_384
from heapq import heappop, heappush
import json
from pathlib import Path
import sys


def check(valid, field):
    if not valid:
        raise ValueError("series mismatch: " + field)


def raw(x):
    return json.dumps(x, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("ascii")


def read(path):
    data = path.read_bytes()
    value = json.loads(data)
    check(raw(value) == data, "encoding")
    return value


def digest(domain, x):
    msg = b"CRYPTOGENESIS/digest/v1\0" + domain + b"\0" + raw(x)
    return sha384(msg).hexdigest() + ":" + sha3_384(msg).hexdigest()


def optimum(jobs):
    """Shortest path over unfinished jobs. Stop when the empty set is settled."""
    start = (1 << len(jobs)) - 1
    queue, best = [(0, start, 0)], {start: 0}
    while queue:
        loss, left, now = heappop(queue)
        if best[left] != loss:
            continue
        if not left:
            return loss
        for i, (duration, deadline, weight) in enumerate(jobs):
            bit = 1 << i
            if left & bit:
                end = now + duration
                value = loss + weight * max(0, end - deadline)
                if value < best.get(left - bit, value + 1):
                    best[left - bit] = value
                    heappush(queue, (value, left - bit, end))


def transitions(jobs, old, method):
    """Count edges by enumerating legal subsets, without running the tested planner."""
    n = len(jobs)
    if method == "ordinary":
        return sum(k.bit_count() for k in range(1 << old, 1 << n))
    prerequisites = []
    for j, (q, e, v) in enumerate(jobs):
        bits = 0
        for i, (p, d, w) in enumerate(jobs):
            if p > q or w < v or (d, p, -w, i) >= (e, q, -v, j):
                continue
            if method != "grouped" or (p, w) == (q, v):
                bits += 1 << i
        prerequisites.append(bits)
    valid = {mask for mask in range(1 << n) if all(
        not ((mask >> i) & 1) or bits & mask == bits for i, bits in enumerate(prerequisites))}
    return sum((m ^ (1 << i)) in valid for m in valid if m >> old
               for i in range(n) if (m >> i) & 1)


def audit(dest, origin, tip):
    root = dest / "history"
    instrument = read(root / "origin")["instrument"]
    check(digest(b"instrument37", instrument) == origin, "pinned origin")
    money = {k: v["balance"] for k, v in instrument["genesis"]["accounts"].items()}
    parent, jobs, costs, gross, working, receipts = origin, [], 0, 0, 0, []
    methods = ("ordinary", "grouped", "cold", "candidate")
    totals = dict.fromkeys(methods, 0)
    order = None
    for height in range(1, 26):
        row = read(root / str(height))
        header = row["block"]["body"]
        check((header["chain_id"], header["height"], header["parent_hash"]) == (origin, height, parent),
              "history")
        before, parent = parent, digest(b"block", header)
        check(raw(row["receipt"]) == raw(dict(height=height, block_hash=parent,
              state_root=header["state_root"], transactions=1)), "receipt")
        item, = header["transactions"]
        tx = item["body"]
        if height <= 15:
            if tx["kind"] == "transfer":
                target, amount = tx["payload"]["to"], tx["payload"]["amount"]
                money[tx["actor"]] -= amount
                money[target] += amount
            continue
        action, data = tx["action"], tx["data"]
        if action == "series-buy":
            check(not order and data["parent"] == before and data["number"] == len(receipts) + 1,
                  "purchase")
            order = data
            check(order["gross"] == 10 and sum(order["costs"].values()) == 5 and
                  money["human"] >= 10 and money["provider"] >= 5, "coverage")
            check(not receipts or gross - costs >= 5, "settled capital")
        elif action == "series-cancel":
            check(order and height == 19, "withdrawal")
            order = None
        else:
            check(action == "series-pay" and order and data["order"] == digest(b"q20-purchase", order),
                  "delivery")
            seed = sha256(("schedule-series-v1/" + order["parent"]).encode()).digest()
            old = len(jobs)
            for k in range(2 if old else 6):
                index = (old + k) % 3
                jobs.append([[2, 4, 7][index], 2 + seed[k] % 32, [7, 5, 3][index]])
            result = data["result"]
            best = optimum(jobs)
            check(raw(result["jobs"]) == raw(jobs) and result["optimum"] == best, "exact objective")
            for name in methods:
                arm = result["arms"][name]
                check(sorted(arm["order"]) == list(range(len(jobs))), "permutation")
                end = loss = 0
                for i in arm["order"]:
                    p, d, w = jobs[i]
                    end += p
                    loss += max(0, (end - d) * w)
                count = transitions(jobs, 0 if name == "cold" else old, name)
                check(loss == arm["loss"] == best and count == arm["transitions"], "work measurement")
                totals[name] += count
            money["human"] -= 10
            money["provider"] += 5
            money["agent"] += 5
            gross += 10
            costs += 5
            working += 5 if receipts else 0
            receipts.append(height)
            order = None
    check(not order and parent == tip and receipts == [17, 21, 23, 25], "pinned close")
    check(sum(money.values()) == 300 and money["provider"] == 12 + gross - costs, "accounts")
    return dict(receipts=receipts, balances=money, gross=gross, costs=costs, net=gross-costs,
                reinvested_within_costs=working, transitions=totals, parent=parent)


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1]), *sys.argv[2:]), indent=2))
