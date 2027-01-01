"""Independent joint-funding replay. Input is the previously certified quote tape.

python3 -B verify_joint.py slates.jsonl
Only input reading and JSON on stdout. No proposer code or libraries imported.
"""
from hashlib import sha256
from itertools import accumulate, product
import json
from pathlib import Path
import sys

TAPE = "4111258268db5524ba527dc1706ed7fddb640b9de4da9fe9c1600e5c9dea239c"
INITIAL = 120


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def load(path):
    raw = Path(path).read_bytes()
    check(sha256(raw).hexdigest() == TAPE, "unverified primary tape")
    paths = {}
    for line in raw.splitlines():
        r = json.loads(line)
        m = r["m"]
        path = paths.setdefault((r["seed"], r["index"]), [])
        check(m["t"] == len(path) and m["power"] in (50, 100), "period or power")
        # Fees for a particular funding mode and period are group-independent.
        # Higher gross cannot rescue failure on either value or sponsor funding.
        # Other eligibility, controls and worker pre-funding were checked on the tape.
        quotes = {}
        for q in r["slates"]:
            workers = [m["providers"][j] for j in q["ids"]]
            check(len(workers) == len(set(p["owner"] for p in workers)) ==
                  len(set(p["zone"] for p in workers)) == 4, "owner or zone")
            check(all(p["online"] and p["capital"] >= p["cost"] + 6 for p in workers), "worker funding")
            check(q["total"] == sum(q["pay"]) and
                  q["cost"] == sum(p["cost"]+p["outside"] for p in workers), "price or cost")
            item = q["total"], q["cost"], q["key"]
            for rule in (("fixed","choice") if q["ids"] == r["fixed"] else ("choice",)):
                if rule not in quotes or item < quotes[rule]:
                    quotes[rule] = item
        path.append((m["income"], m["power"], m["value"], quotes))
    check(len(paths) == 384 and all(len(p)==12 for p in paths.values()), "incomplete sample")
    return list(paths.values())


def financing(mode, review):
    """Return reviewer own debit and helper debit, including any transfer fee."""
    if review >= 12:
        return 12, 0
    if mode == "self":
        return None
    if mode == "advance":
        return review, 12-review+3
    if mode == "cosign":
        own = review//3*3
        return own, 12-own
    raise ValueError("unknown funding rule")


def security(costs, fees):
    # Negative cumulative cash balance from zero is the funding required at
    # that prefix. A separate cash replay settles as much as funded each period.
    flows = [f-c for f,c in zip(fees,costs,strict=True)]
    prefixes = list(accumulate(flows,initial=0))
    need = -min(prefixes)
    low = INITIAL + min(prefixes)
    cash = INITIAL
    missing = 0
    for flow in flows:
        cash += flow
        if cash < 0:
            missing -= cash
            cash = 0
    check(missing == max(0,-low) and cash == INITIAL+sum(flows)+missing, "cash reconstruction")
    return need, low, missing


def evaluate(paths, rule, mode, R, H):
    row = dict(rule=rule, mode=mode, R=R, H=H, orders=0, covered_paths=0, covered_orders=0,
               min_opening_sum=0, zero_fee_opening_sum=0, helper_debit=0,
               receipts=0, payer=0, surplus=0)
    for path in paths:
        buyer, reviewer, helper = 800,R,H
        orders = 0
        prices = 0
        fees, costs = [], []
        for income, power, value, quotes in path:
            buyer += income
            row["surplus"] -= 10
            costs.append(1000//power)
            fees.append(0)
            funding = financing(mode, reviewer)
            if rule not in quotes or funding is None:
                continue
            own, gift = funding
            gross, resource, _ = quotes[rule]
            network = 24 + 4*6 + own + gift
            check(network in (60,63) and own <= reviewer, "charges")
            if (helper < gift or buyer < gross+24 or
                    100*value <= power*(gross+network)):
                continue
            # A rejected prospective order has no charges or donation.
            reviewer -= own
            helper -= gift
            buyer -= gross+24
            orders += 1
            prices += gross
            costs[-1] += 100//power
            fees[-1] = network
            row["surplus"] += value-resource-1
        outlay = 800 + sum(p[0] for p in path) - buyer
        check(min(buyer,reviewer,helper)>=0 and outlay==prices+24*orders, "sponsor solvency")
        check(outlay+(R-reviewer)+(H-helper) == prices-24*orders+sum(fees), "service cash balance")
        need, low, gap = security(costs,fees)
        check(low == INITIAL-need and (low>=0)==(gap==0), "security coverage")
        row["orders"] += orders
        row["covered_paths"] += int(not gap)
        row["covered_orders"] += orders if not gap else 0
        row["min_opening_sum"] += need
        row["zero_fee_opening_sum"] += sum(costs)
        row["helper_debit"] += H-helper
        row["receipts"] += sum(fees)
        row["payer"] += outlay
    return row


def run(path):
    paths = load(path)
    variants = product(("fixed","choice"),("self","advance","cosign"),(2,14,144),(0,13,39,144))
    return [evaluate(paths,*settings) for settings in variants]


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]),separators=(",",":")))
