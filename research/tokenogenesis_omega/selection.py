"""Integer-exact service sizing. No network, ledger, keys, or dependencies."""
from fractions import Fraction as F
from itertools import combinations
from math import comb, expm1, log1p, sqrt
from pathlib import Path
from random import Random
import json

N = 100000
BUDGET = F(1, 1000)
SHOCK = F(1, 100000)
MAX = 256
H = (1, 365, 10000, 1000000)
PCT = (10, 1, 5, 15, 20, 30)
SAMPLE = (4, 7, 13, 19, 20, 31, 32, 49, 52, 64, 67, 87, 88, 89, 100, 128, 172, 256)
HERE = Path(__file__).parent


def quorum(n):
    return 2*n//3 + 1


def shortfall(population, absent, n, q):
    """Uniform n-subset of N with K unavailable, shortfall if X > n-q."""
    if not (1 <= q <= n <= population and 0 <= absent <= population):
        raise ValueError("invalid finite population or threshold")
    lo = max(n-q+1, n-population+absent)
    hi = min(n, absent)
    if lo > hi:
        return F(0)
    term = comb(absent, lo) * comb(population-absent, n-lo)
    total = term
    for k in range(lo, hi):
        term, remainder = divmod(term * (absent-k) * (n-k),
                                 (k+1) * (population-absent-n+k+1))
        if remainder:
            raise ArithmeticError("nonintegral hypergeometric term")
        total += term
    return F(total, comb(population, n))


def prefix(population, absent, cap):
    """Independent check. Count ordered prefixes by appending one new seat."""
    dist = [1]
    total = 1
    for used in range(cap):
        new = [0] * (used+2)
        for k, count in enumerate(dist):
            new[k] += count * (population-absent-used+k)
            new[k+1] += count * (absent-k)
        total *= population-used
        dist = new
        if min(new) < 0 or sum(new) != total:
            raise ArithmeticError("ordered population conservation")
        yield F(sum(new[used+2-quorum(used+1):]), total)


def validate_small():
    count = 0
    for N0 in range(4, 13):
        for absent in range(N0+1):
            for n in range(4, N0+1):
                cases = list(combinations(range(N0), n))
                bad = sum(sum(i >= absent for i in case) < quorum(n) for case in cases)
                if F(bad, len(cases)) != shortfall(N0, absent, n, quorum(n)):
                    raise ArithmeticError("small subset disagreement")
                count += 1
    return count


def iid(p, epochs):
    return 1.0 if p == 1 else -expm1(epochs*log1p(-float(p)))


def clusters(n, group):
    # All seats in each group share a single outage, groups mutually independent.
    if n % group:
        raise ValueError("equal group sizes required")
    m = n//group
    return F(sum(comb(m, i)*9**(m-i) for i in range((n-quorum(n))//group+1, m+1)), 10**m)


def sample_check():
    rng = Random(184870)
    trials = 50000
    failures = sum(sum(i < N//10 for i in rng.sample(range(N), 20)) > 6 for _ in range(trials))
    p = failures/trials
    z = 1.95996398454
    middle = (p + z*z/(2*trials))/(1+z*z/trials)
    radius = z * sqrt((p*(1-p)+z*z/(4*trials))/trials)/(1+z*z/trials)
    exact = float(shortfall(N, N//10, 20, 14))
    return dict(trials=trials, seed=184870, failures=failures, rate=p,
                wilson95=[middle-radius, middle+radius], exact=exact,
                interval_contains_exact=middle-radius <= exact <= middle+radius)


def optimize(table, h, cap=MAX, budget=BUDGET, shock=F(0)):
    eligible = [n for n, p in table.items() if n <= cap and h*(shock+(1-shock)*p) <= budget]
    least = min(eligible, default=None)
    grid = min((n for n in eligible if n & (n-1) == 0), default=None)
    landmarks = min((n for n in eligible if n in (4, 13, 20, 32, 49, 64, 128)), default=None)
    return dict(draws=h, least=least, power_two=grid, landmarks=landmarks,
                saved_vs_power_two=grid-least if grid else None,
                votes=quorum(least) if least else None,
                bound=float(h*(shock+(1-shock)*table[least])) if least else None,
                at_most_13=least if least and least <= 13 else None,
                at_most_49=least if least and least <= 49 else None)


def partitions(total, k, cap):
    if not k:
        if not total:
            yield ()
        return
    for s in range(min(cap, total-k+1), (total+k-1)//k-1, -1):
        for tail in partitions(total-s, k-1, s):
            yield (s,)+tail


def fatal_subsets(pattern):
    """Counts by number of jointly unavailable independent domains."""
    k = len(pattern)
    dist = {(0,0):1}
    for size in pattern:
        partial = dist.copy()
        for (i, load), count in dist.items():
            key = (i+1, load+size)
            partial[key] = partial.get(key,0) + count
        dist = partial
    threshold = sum(pattern)-quorum(sum(pattern))
    bad = [sum(c for (r, load), c in dist.items() if r == j and load > threshold) for j in range(k+1)]
    direct = [sum(sum(group) > threshold for group in combinations(pattern, j)) for j in range(k+1)]
    if bad != direct:
        raise ArithmeticError("domain subset disagreement")
    return bad


def explore_domains():
    out = []
    for k in range(4,13):
        balanced = tuple(sorted((20//k + int(i < 20%k) for i in range(k)), reverse=True))
        limit = next(i for i,x in enumerate(fatal_subsets(balanced)) if x)
        cases = []
        for pattern in partitions(20, k, balanced[0]):
            counts = fatal_subsets(pattern)
            if next(i for i,x in enumerate(counts) if x) < limit:
                continue
            risks = {p:F(sum(c * p**i * (100-p)**(k-i) for i,c in enumerate(counts)), 100**k) for p in PCT}
            cases.append((pattern, counts, sum(x*x for x in pattern), risks))
        baseline = next(r for r in cases if r[0]==balanced)
        chosen = min(cases, key=lambda r:(r[3][10], r[2], r[0]))
        frontier = [z for z in cases if not any(t[2] <= z[2] and t[3][10] <= z[3][10] and
                    (t[2] < z[2] or t[3][10] < z[3][10]) for t in cases)]
        out.append(dict(domains=k, patterns=len(cases), tolerated=limit-1, maximum=balanced[0],
            balanced=balanced, candidate=chosen[0], balanced_hhi=baseline[2]/400, candidate_hhi=chosen[2]/400,
            balanced_counts=baseline[1], candidate_counts=chosen[1],
            frontier=[dict(loads=t[0], hhi=t[2]/400, shortfall=float(t[3][10])) for t in frontier],
            sensitivities=[dict(pct=p, balanced=float(baseline[3][p]), candidate=float(chosen[3][p]),
                           best=float(min(r[3][p] for r in cases))) for p in PCT]))
    return out


def run():
    result = dict(model="uniform-distinct-controllers/service-shortfall/v1", population=N,
                  budget=float(BUDGET), shared_shock=float(SHOCK), design_pct=10, cap=MAX,
                  domain_plans=explore_domains(), small_checks=validate_small(), ordered_checks=0, monte_carlo=sample_check(),
                  rows=[], choices=[], shared_choices=[], frontiers={}, clustered=[],
                  research_arithmetic="PASS", field="HOLD")
    for pct in PCT:
        absent = N*pct//100
        table = {}
        for n, other in enumerate(prefix(N, absent, MAX), 1):
            if n < 4:
                continue
            q = quorum(n)
            p = shortfall(N, absent, n, q)
            if p != other:
                raise ArithmeticError("ordered prefixes disagree")
            result["ordered_checks"] += 1
            table[n] = p
            if n in SAMPLE:
                shock = SHOCK+(1-SHOCK)*p
                result["rows"].append(dict(n=n, q=q, offline_pct=pct, overlap=2*q-n,
                    votes=q, one_draw=float(p), million_bound=float(min(1,H[-1]*p)),
                    million_iid=iid(p,H[-1]), common_bound=float(min(1,H[-1]*shock)),
                    common_one=float(shock), stricter_one=float(shortfall(N, absent, n, q+1))))
        front = []
        for n, p in table.items():
            if not front or p < table[front[-1]]:
                front.append(n)
        # All dimensions weakly improve as n decreases except the shortfall.
        direct = [n for n in table if not any(t < n and quorum(t) <= quorum(n) and table[t] <= table[n] for t in table)]
        if direct != front:
            raise ArithmeticError("Pareto disagreement")
        result["frontiers"][str(pct)] = front
        for h in H:
            choice = optimize(table, h)
            if choice["least"] and choice["least"] not in front:
                raise ArithmeticError("dominated solution")
            scan = next((n for n in range(4,MAX+1) if h*table[n] <= BUDGET), None)
            if scan != choice["least"]:
                raise ArithmeticError("linear scan disagreement")
            choice["linear_scan"] = scan
            result["choices"].append(dict(offline_pct=pct, **choice))
            result["shared_choices"].append(dict(offline_pct=pct, **optimize(table, h, shock=SHOCK)))
    for n, groups in ((4,(1,4)), (20,(1,2,4,5,20)), (32,(1,2,4,8,32)), (49,(1,7,49))):
        for group in groups:
            result["clustered"].append(dict(n=n, seats_per_group=group, groups=n//group,
                known_group_within_count_cap=group <= (n-1)//3, p=float(clusters(n,group))))
    return result


if __name__ == "__main__":
    output = run()
    (HERE/"selection.json").write_text(json.dumps(output, indent=2, sort_keys=True, allow_nan=False)+"\n", encoding="utf-8")
    print(output["monte_carlo"])
    print(*[r for r in output["choices"] if r["offline_pct"]==10 or r["draws"]==1000000], sep="\n")
