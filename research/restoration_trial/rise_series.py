"""Four service batches. Pure deterministic computation. No authority or payment."""
from hashlib import sha256
from statistics import median
from time import perf_counter_ns

if __package__:
    from . import rise_work as work
else:
    import rise_work as work


def append(jobs, parent):
    """Stable labels. Each purchase is seeded by the prior certified tip."""
    if len(jobs) not in (0, 6, 8, 10) or not isinstance(parent, str) or not parent:
        raise ValueError("input outside the four-order series")
    raw = sha256(("schedule-series-v1/" + parent).encode("ascii")).digest()
    batch = jobs[:]
    for i in range(2 if jobs else 6):
        p, w = ((2, 7), (4, 5), (7, 3))[len(batch) % 3]
        batch.append([p, 2 + raw[i] % 32, w])
    return batch


def _precedence(jobs, grouped):
    after = [0] * len(jobs)
    for i, (p, d, w) in enumerate(jobs):
        for j, (q, e, v) in enumerate(jobs):
            if grouped and (p != q or w != v):
                continue
            if p <= q and d <= e and w >= v and ((p, d, w) != (q, e, v) or i < j):
                after[i] |= 1 << j
    return after


def _solution(table, full):
    reverse = []
    while full:
        last = table[full][1]
        reverse.append(last)
        full ^= 1 << last
    return reverse[::-1]


def _solve(jobs, cache, method):
    """Compute minimum losses over feasible prefixes. A cached entry stores loss and last job."""
    full = (1 << len(jobs)) - 1
    transitions = reused = 0
    table = {0: (0, -1)}
    if method == "ordinary":
        # Baseline exploits contiguous old labels, reusing all previously solved masks.
        table = list(cache) or [(0, -1, 0)]
        reused = len(table) - 1
        for mask in range(len(table), full + 1):
            bit = mask & -mask
            end = table[mask ^ bit][2] + jobs[bit.bit_length() - 1][0]
            remaining = mask
            best = None
            while remaining:
                bit = remaining & -remaining
                remaining ^= bit
                i = bit.bit_length() - 1
                _, due, weight = jobs[i]
                cost = table[mask ^ bit][0] + ((end - due) * weight if end > due else 0)
                if best is None or cost < best[0]:
                    best = cost, i
                transitions += 1
            table.append((*best, end))
        checks = 0
    else:
        after = _precedence(jobs, method == "grouped")
        checks = len(jobs) ** 2

        # A new, earlier deadline may invalidate whole prefixes. Only a new
        # predecessor of an old label can invalidate an old feasible mask.
        forbidden = 0
        if cache:
            old_count = max(cache).bit_length()
            for successors in after[old_count:]:
                forbidden |= successors
            cache = {k: v for k, v in cache.items() if not k & forbidden}

        def solve(mask, end):
            nonlocal transitions, reused
            if mask not in table:
                if mask in cache:
                    reused += 1
                    table[mask] = cache[mask]
                else:
                    best = None
                    for i, (p, d, w) in enumerate(jobs):
                        bit = 1 << i
                        if mask & bit and not mask & after[i]:
                            transitions += 1
                            cost = solve(mask ^ bit, end - p) + max(0, end - d) * w
                            if best is None or cost < best[0]:
                                best = cost, i
                    table[mask] = best
            return table[mask][0]

        solve(full, sum(j[0] for j in jobs))
        # Keep feasible subproblems for reconstruction and future batches.
        table.update(cache)
    return dict(loss=table[full][0], order=_solution(table, full), transitions=transitions,
                reused=reused, kept=len(table), pairs=checks), table


def oracle(jobs):
    """Independent forward relaxation. No cache, precedence relation or last-job solver."""
    values = [None] * (1 << len(jobs))
    values[0] = 0
    for mask, value in enumerate(values):
        ready = sum(j[0] for i, j in enumerate(jobs) if (mask >> i) & 1)
        for i, (duration, due, weight) in enumerate(jobs):
            if (mask >> i) & 1:
                continue
            target = mask + (1 << i)
            end = ready + duration
            loss = value + (weight * (end - due) if end > due else 0)
            if values[target] is None or loss < values[target]:
                values[target] = loss
    return values[-1]


def _compare(jobs, caches, samples):
    if samples is not None:
        elapsed = {name: [] for name in (*caches, "oracle", "dispatch")}
        names = list(elapsed)
        for n in range(len(names)):
            for name in names[n:] + names[:n]:
                start = perf_counter_ns()
                if name == "oracle":
                    oracle(jobs)
                elif name == "dispatch":
                    work._alternative(jobs, work._loss)
                else:
                    _solve(jobs, caches[name], name)
                elapsed[name].append(perf_counter_ns() - start)
        samples.append({key: int(median(v)) for key, v in elapsed.items()})

    optimum = oracle(jobs)
    result = {}
    for method, old in caches.items():
        row, table = _solve(jobs, old, method)
        if (sorted(row["order"]) != list(range(len(jobs))) or row["loss"] != optimum
                or work._check_loss(jobs, row["order"]) != optimum):
            raise ValueError("ordering or loss disagrees with independent verifier")
        if method != "cold":
            caches[method] = table
        result[method] = row
    dispatch = work._alternative(jobs, work._loss)
    if work._check_loss(jobs, dispatch["order"]) != dispatch["loss"] or dispatch["loss"] < optimum:
        raise ValueError("dispatch score")
    return dict(jobs=jobs, optimum=optimum, dispatch=dispatch, arms=result)


def study(parents, samples=None):
    """Reconstruct all tables from certified predecessors. No trusted external cache."""
    if type(parents) is not list or not 1 <= len(parents) <= 4:
        raise ValueError("one through four purchases")
    jobs, results = [], []
    methods = ("ordinary", "grouped", "cold", "candidate")
    caches = {m: {} for m in methods}
    for parent in parents:
        jobs = append(jobs, parent)
        results.append(_compare(jobs, caches, samples))
    totals = {m: sum(r["arms"][m]["transitions"] for r in results) for m in methods}
    reduced = all(totals["candidate"] < totals[m] for m in methods[:-1])
    stress = [[i + 1, due, i + 1] for i, (_, due, _) in enumerate(jobs)]
    return dict(orders=results, transitions=totals, strictly_lower=reduced,
                adverse=_compare(stress, {m: {} for m in methods}, samples),
                external_value=False, recursive_gain=False, further_obligation=False)
