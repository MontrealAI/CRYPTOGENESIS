"""Exploratory, path-wise exact frontiers over the verified primary stream.
Usage: python3 -B pareto.py slates.jsonl > pareto.json
"""
import json
import sys
from collections import Counter
from hashlib import sha256

DIGEST = "4111258268db5524ba527dc1706ed7fddb640b9de4da9fe9c1600e5c9dea239c"
RULES = ("fixed", "cash", "resource", "affordable_resource", "terminal_resource")


def check(truth):
    if not truth:
        raise ValueError("frontier verification failed")


def prepare(raw):
    rows = []
    for t,r in enumerate(raw):
        m = r["m"]
        check(m["t"]==t and r["X"]==153)
        choices = [(q["total"],m["value"]-q["cost"],tuple(q["ids"]),q["ids"]==r["fixed"])
                   for q in r["slates"] if 100*m["value"]>(q["total"]+60)*m["power"]]
        rows.append((m["income"],choices))
    return rows


def causal(rows,policy):
    gross = surplus = count = 0
    cash, reviewer = 800,144
    for t,(income, offers) in enumerate(rows):
        cash += income
        if reviewer < 12:
            continue
        if policy=="fixed":
            offers = [q for q in offers if q[3]]
        if policy=="affordable_resource" or (policy=="terminal_resource" and t==11):
            offers = [q for q in offers if q[0]+24 <= cash]
        if not offers:
            continue
        by_cost = policy in ("resource","affordable_resource") or (policy=="terminal_resource" and t==11)
        order = (lambda q: (-q[1],q[0],q[2])) if by_cost else (lambda q:(q[0],-q[1],q[2]))
        price,value,_,_ = min(offers,key=order)
        if price+24 > cash:
            continue
        cash -= price+24
        reviewer -= 12
        gross += price
        count += 1
        surplus += value
    return count,gross,surplus


def same_count(points):
    # A one-dimensional sweep after grouping by count, preserving gross / surplus trade-offs.
    out = []
    high = {}
    for k,g,s in sorted(points,key=lambda x:(x[0],x[1],-x[2])):
        if k not in high or s > high[k]:
            high[k] = s
            out.append((k,g,s))
    return out


def frontier(points):
    # Strict domination requires a weak gain in all three plus one strict gain.
    candidates = same_count(points)
    return [q for q in candidates if not any(r[0]>q[0] and r[1]<=q[1] and r[2]>=q[2] for r in candidates)]


def exact(rows):
    states = [(0,0,0)]
    funds = 800
    for income, offers in rows:
        funds += income
        new = set(states)
        for n,g,s in states:
            if 12*(n+1)>144:
                continue
            for cost, value, _, _ in offers:
                if g + cost + 24*(n+1) <= funds:
                    new.add((n+1,g+cost,s+value))
        states = same_count(new)
    return frontier(states)


def crosscheck(rows):
    # Separate recurrence. For every attainable (count, surplus) retain the
    # largest remaining cash. Never compare states at different surplus levels.
    balances = {(0,0):800}
    for income, offers in rows:
        nxt = {pair:x+income for pair,x in balances.items()}
        for (n,s), x in balances.items():
            for price, value, _, _ in offers:
                left = x+income-price-24
                if left>=0 and (n+1)*12<=144:
                    nxt[n+1,s+value] = max(left,nxt.get((n+1,s+value),-1))
        balances = nxt
    end = 800+sum(r[0] for r in rows)
    points = [(n,end-x-24*n,s) for (n,s),x in balances.items()]
    out = []
    best = {}
    for n,g,s in sorted(points,key=lambda z:(z[1],-z[0],-z[2])):
        if all(k<n or v<s for k,v in best.items()):
            out.append((n,g,s))
            best[n] = s
    return sorted(out)


def run(path):
    with open(path,"rb") as f:
        blob = f.read()
    check(sha256(blob).hexdigest()==DIGEST)
    data = [json.loads(line) for line in blob.splitlines()]
    out = {}
    totals = Counter()
    dominated = Counter()
    mult = 0
    schedule = [(0,0,0)]
    gap = []
    delta = Counter()
    npoints = Counter()
    for i in range(0,len(data),12):
        part = data[i:i+12]
        seed,index = part[0]["seed"],part[0]["index"]
        rows = prepare(part)
        front = exact(rows)
        check(front==crosscheck(rows))
        npoints[len(front)] += 1
        cap = front[-1][0]
        top = [v for v in front if v[0]==cap]
        schedule = same_count(set((n+k,g+price,s+value) for n,g,s in schedule for k,price,value in top))
        choices = {p:causal(rows,p) for p in RULES}
        check(choices["cash"][0]==choices["terminal_resource"][0])
        check(choices["cash"][2]<=choices["terminal_resource"][2])
        choices["max_count_min_gross"] = top[0]
        choices["max_count_max_surplus"] = top[-1]
        choices["max_surplus"] = max(front,key=lambda v:(v[2],v[0],-v[1]))
        for k,(n,g,s) in choices.items():
            totals[k,"count"] += n
            totals[k,"gross"] += g
            totals[k,"surplus"] += s
            dominated[k] += int((n,g,s) not in front)
        if choices["cash"][0] < cap:
            gap.append([seed,index,choices["cash"],top[0],top[-1]])
        delta[cap-choices["cash"][0]] += 1
        options = 1
        for _, offers in rows:
            options *= 1+len(offers)
        mult += options
        out.setdefault(seed,[]).append([index,front,[choices[r] for r in RULES]])
    summary = {k:{a:totals[k,a] for a in ("count","gross","surplus")} for k in choices}
    for k,v in summary.items():
        v["payer"] = v["gross"]+24*v["count"]
        v["dominated_paths"] = dominated[k]
    check(summary["cash"]["count"]==428 and summary["fixed"]["count"]==352 and schedule[0][0]==429)
    check(all(len(paths)==96 for paths in out.values()) and len(out)==4)
    return dict(status="PASS",scope="exploratory, finite primary stream, no authority",
                stream_sha256=DIGEST,summary=summary, pre_budget_sequences_summed=mult,
                count_gap_paths=gap, count_gap_histogram=dict(delta), frontier_size_histogram=dict(npoints),
                pooled_max_count_frontier=schedule, path_rule_order=RULES,
                path_format="[index, list of efficient (count,gross,surplus), rule outcomes in stated order]",
                paths=out)


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]),separators=(",",":")))
