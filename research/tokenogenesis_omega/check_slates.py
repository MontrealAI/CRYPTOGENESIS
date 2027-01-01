"""Independent R6 study-01 checker. Usage: python3 check_slates.py path/to/slates.jsonl

Read-only. Uses integer arithmetic and the standard library. Regenerates the original
periods directly, verifies every grouping, and checks that S-1 is impossible.
No calls into the proposer, its optimizer or its random number generator.
"""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
import sys

CONFIRM = int(sha256(b"e182f87cda44834c68e74d972fd1a9135703f575/tokenogenesis/01/confirm").hexdigest()[:8], 16)
SEEDS = [470598196, 0x89748cbf, 0x9203ba52, CONFIRM]
SHOCKS = "normal drought inflation surge exit capture control cost".split()
SLOTS = tuple(combinations(range(7),4))
PAIRS = tuple(combinations(range(4),2))


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def ceildiv(x, d):
    return -(-x//d)


def regenerate(seed, index):
    # docs/tokenogenesis/engine.js lines 6-44. Unsigned 32-bit linear congruence.
    state = (seed + index*2654435761) % 2**32
    def rand(n):
        nonlocal state
        state = (1664525*state+1013904223) % 2**32
        return state*n//2**32
    pool = [dict(i=i, owner=i%6, zone=i%5, fixed=16+rand(18), outside=3+rand(9),
                 capital=24+rand(68), ask=2+rand(8), skill=rand(5)) for i in range(7)]
    shock = SHOCKS[index%8]
    for t in range(12):
        active = shock if t>=4 else "normal"
        P = 50 if active=="inflation" else 100
        demand = 0 if active=="drought" else 4 if active=="surge" else 1+rand(2)
        buyers = [v+rand(32) for v in [54,72,82,115]]
        eligible = [v for v in buyers if demand and 100*v >= 65*P]
        scale = 2 if demand==4 else 1
        providers = []
        for p in pool:
            q = p.copy()
            if active=="control":
                q["owner"] %= 3
            q["online"] = not (active=="exit" and p["zone"]<3) and rand(100)>=3
            cost = p["fixed"] + demand*(6-p["skill"]) + rand(6)
            q["cost"] = ceildiv(cost*(2 if active=="cost" else 1)*(9 if t>=8 else 10),10)
            providers.append(q)
        yield dict(shock=shock, t=t, power=P, income=len(eligible)*65*scale,
                   value=sum(eligible)*scale, providers=providers, bribe=6+rand(5),
                   audit=30 if active=="capture" else 90, cartel=35 if active=="capture" else 5)


def prices(m):
    P, audit, b = m["power"], m["audit"], m["bribe"]
    margin = max(100*b, 50*m["cartel"])
    result = []
    for r in m["providers"]:
        cost, outside = r["cost"], r["outside"]
        minimum = max(100*cost,20*cost+100*b)+100*outside+margin+1
        result.append(ceildiv(minimum*100, audit*P))
    return result


def menus(m, floors):
    providers = m["providers"]
    alternatives, competitive = [], set()
    for ids in SLOTS:
        selected = [providers[i] for i in ids]
        if any(len({p[attr] for p in selected}) < 4 for attr in ("owner","zone")):
            continue
        if not all(p["online"] and p["capital"]>=p["cost"] and
                   floors[p["i"]]*m["power"]>100*(p["cost"]+p["outside"]) for p in selected):
            continue
        alternatives.append((sum(floors[i] for i in ids), ids))
        if all(p["capital"]>=p["cost"]+6 for p in selected):
            competitive.add(ids)
    return min(alternatives)[1] if alternatives else None, competitive


def check_incentives(m, selected, payments):
    """Max-plus recursion on (fabrications, censorships, anyone changed).
    Every profile belongs to one state. Only its largest gain can bind.
    """
    P, d, b = m["power"], m["audit"], m["bribe"]
    values = {(0,0,False):0}
    for p, pay in zip(selected, payments, strict=True):
        gross = P*pay
        honest = gross-100*(p["cost"]+p["outside"])
        require(honest > 6*P, "nonpositive net honest utility")
        reduced = gross*(100-d)//100
        options = [0,0,reduced-40*p["cost"],reduced,gross-gross*d//100+100*b-80*p["cost"],honest-100]
        gains = [0]+[v-honest+6*P for v in options[1:5]]+[-100]
        next_values = {}
        for (f,z,changed), score in values.items():
            for a,gain in enumerate(gains):
                key = (f+(a==3), z+(a==4), changed or a!=0)
                if key not in next_values or next_values[key] < score+gain:
                    next_values[key] = score+gain
        values = next_values
    worst = max(score+100*(m["cartel"]*(f>=2)+b*(z>=2)+153*(z>=3))
                for (f,z,changed),score in values.items() if changed)
    require(worst == -100, "nonhonest profile does not lose at least one credit")


def possible(lo, hi, pairs, total):
    # Necessary payment-sum constraints only. Disproving their feasibility
    # disproves feasibility in the full game. Split interval boxes recursively.
    while True:
        old = (tuple(lo),tuple(hi))
        sl, su = sum(lo), sum(hi)
        if sl > total or su < total or any(x>y for x,y in zip(lo,hi)):
            return False
        for i in range(4):
            lo[i] = max(lo[i], total-su+hi[i])
            hi[i] = min(hi[i], total-sl+old[0][i])
        for i,j,t in pairs:
            lo[i] = max(lo[i], t-hi[j])
            lo[j] = max(lo[j], t-hi[i])
        if old == (tuple(lo),tuple(hi)):
            break
    if sum(lo) == total:
        return all(lo[i]+lo[j]>=t for i,j,t in pairs)
    k = max(range(4), key=lambda i: hi[i]-lo[i])
    mid = (hi[k]+lo[k])//2
    upper = hi.copy()
    upper[k] = mid
    lower = lo.copy()
    lower[k] = mid+1
    return possible(lo, upper, pairs, total) or possible(lower, hi, pairs, total)


def least_cost(m, selected, floors, total):
    """Singleton, two-provider and three-provider necessary conditions."""
    P, d, b = m["power"], m["audit"], m["bribe"]
    D, rem = divmod(P*d,100)
    require(D>0 and not rem, "nonintegral detection slope")
    fake = [100*(p["cost"]+p["outside"])+6*P for p in selected]
    miss = [20*p["cost"]+100*(p["outside"]+b)+6*P for p in selected]
    singleton = [max(f,ceildiv(max(a,c)+100,D)) for f,a,c in zip(floors,fake,miss)]
    triple = [ceildiv(sum(miss)-v+100*(b+153+1),D) for v in miss]
    lb = max(sum(singleton), ceildiv(sum(triple),3), max(a+t for a,t in zip(singleton,triple)))
    require(total>=lb, "below a necessary price bound")
    if total == lb:
        return "tight_lower_bound"
    pairs = [(i,j,ceildiv(100+max(fake[i]+fake[j]+100*m["cartel"],miss[i]+miss[j]+100*b),D))
             for i,j in PAIRS]
    require(not possible(singleton,[total-1-t for t in triple],pairs,total-1), "unproved minimum")
    return "excluded_one_less"


def acceptable(m, gross):
    return gross is not None and (gross+60)*m["power"] < 100*m["value"]


def period(row, m, stats):
    require(row["X"]==153 and row["m"]==m, "R6 generator mismatch")
    F = prices(m)
    fixed, competitive = menus(m, F)
    require(row["fixed"] == (list(fixed) if fixed else None), "original slate discrepancy")
    priced = {}
    for item in row["slates"]:
        ids = tuple(item["ids"])
        require(ids in competitive and ids not in priced, "duplicate or ineligible slate")
        selected = [m["providers"][i] for i in ids]
        floors = [F[i] for i in ids]
        pay = item["pay"]
        require(item["floors"] == floors and sum(floors)==item["floor"], "tariff mismatch")
        require(item["owners"] == [p["owner"] for p in selected] and
                item["cost"] == sum(p["cost"]+p["outside"] for p in selected), "resource mismatch")
        require(len(pay)==4 and all(type(x) is int and x>=f for x,f in zip(pay,floors)), "price below floor")
        require(type(item["total"]) is int and item["total"] == sum(pay), "incorrect total")
        check_incentives(m,selected,pay)
        method = least_cost(m, selected, floors, sum(pay))
        stats[method] += 1
        priced[ids] = sum(pay)
    require(competitive == set(priced), "missing a feasible group")
    f = priced.get(fixed)
    best = min(priced.values(), default=None)
    stats["slates"] += len(priced)
    stats["periods"] += 1
    stats["fixed_original"] += int(fixed is not None)
    stats["fixed_eligible"] += int(f is not None)
    stats["any_eligible"] += int(best is not None)
    stats["best_positive"] += int(acceptable(m,best))
    stats["fixed_positive"] += int(acceptable(m,f))
    if f is not None:
        require(best <= f,"dominated by repriced fixed group")
        stats["fixed_minus_best_all"] += f-best
        stats["strict_all"] += int(best<f)
        if acceptable(m,f) and acceptable(m,best):
            stats["both_positive"] += 1
            stats["strict_matched"] += int(best<f)
            stats["fixed_gross_matched"] += f
            stats["best_gross_matched"] += best
            stats["matched_savings"] += f-best
    return m["income"], f if acceptable(m,f) else None, best if acceptable(m,best) else None


def paths(rows, stats):
    # Evaluate every binary subset. Use prefix cash, with no inter-period borrowing.
    for col, label in ((1,"fixed"),(2,"best")):
        cash, review, count, cost = 800, 144, 0, 0
        for row in rows:
            cash += row[0]
            if row[col] is not None and cash>=row[col]+24 and review>=12:
                cash -= row[col]+24
                review -= 12
                cost += row[col]
                count += 1
        stats[label+"_filled"] += count
        stats[label+"_full_paths"] += int(count==12)
        stats[label+"_gross"] += cost
        upper = 0
        for mask in range(4096):
            cash, review = 800,144
            for i,row in enumerate(rows):
                cash += row[0]
                if mask & (1<<i):
                    if row[col] is None or row[col]+24>cash or review<12:
                        break
                    cash -= row[col]+24
                    review -= 12
            else:
                upper = max(upper,mask.bit_count())
        require(upper>=count, "inconsistent path bound")
        stats[label+"_upper"] += upper
        stats[label+"_masks"] += 4096


def verify(filename):
    cohorts = {}
    sums = Counter()
    digest = sha256()
    with open(filename,"rb") as stream:
        for seed in SEEDS:
            stats = Counter(tight_lower_bound=0,excluded_one_less=0)
            for index in range(96):
                path = []
                for m in regenerate(seed,index):
                    line = stream.readline()
                    digest.update(line)
                    row = json.loads(line)
                    require((row["seed"],row["index"])==(seed,index), "unexpected or missing period")
                    path.append(period(row,m,stats))
                paths(path,stats)
            sums.update(stats)
            cohorts[str(seed)] = dict(stats)
        require(not stream.read(), "unexpected additional rows")
    return dict(cohorts=cohorts, totals=dict(sums), stream_sha256=digest.hexdigest(),
                confirmation_seed=CONFIRM,status="PASS")


if __name__ == "__main__":
    print(json.dumps(verify(sys.argv[1]),sort_keys=True,indent=2))
