"""R311-05. Paired scheduling ablations on the two certified TEST results only."""
from statistics import median
from time import perf_counter_ns

if __package__:
    from . import rise_work as work
else:
    import rise_work as work


def _kernel(jobs, retained, filtered):
    """Ordinary subset memoization with an optional exact lower-bound filter.

    Visit last jobs by ascending index. A tie cannot replace the earlier job.
    For nonnegative weighted tardiness, the prefix alone bounds the candidate.
    """
    table = retained[:] or [0]
    visits = evaluated = checks = 0
    for mask in range(len(table), 1 << len(jobs)):
        members = [i for i in range(len(jobs)) if mask & (1 << i)]
        end = sum(jobs[i][0] for i in members)
        best = None
        for i in members:
            visits += 1
            prefix = table[mask ^ (1 << i)]
            if filtered:
                checks += 1
                if best is not None:
                    checks += 1
                    if prefix >= best:
                        continue
            _, due, weight = jobs[i]
            evaluated += 1
            candidate = prefix + max(0, end - due) * weight
            if best is None or candidate < best:
                best = candidate
                if filtered:
                    checks += 1
                    if best == 0:
                        break
        table.append(best)

    # Identical reconstruction in both arms, outside the measured inner loop.
    mask = len(table) - 1
    reverse = []
    while mask:
        members = [i for i in range(len(jobs)) if mask & (1 << i)]
        end = sum(jobs[i][0] for i in members)
        last = min(members, key=lambda j: table[mask ^ (1 << j)] +
                   max(0, end - jobs[j][1]) * jobs[j][2])
        reverse.append(last)
        mask ^= 1 << last
    return table, reverse[::-1], visits, evaluated, checks


def _dispatch(first, jobs):
    """Conventional local search plus all placements preserving the incumbent order."""
    count = 0

    def score(batch, order):
        nonlocal count
        count += 1
        return work._loss(batch, order)

    baseline = work._alternative(jobs, score)
    best = baseline["loss"], baseline["order"]
    for i in range(7):
        prefix = first["order"][:]
        prefix.insert(i, 6)
        for j in range(8):
            trial = prefix[:]
            trial.insert(j, 7)
            best = min(best, (score(jobs, trial), trial))
    return dict(loss=best[0], order=best[1], schedule_evaluations=count,
                transitions=0, checks=0, evaluated=0, units=0, reused_states=0, exact=False)


def _runs(first, second):
    jobs, cache = second["jobs"], first["retained"]

    def delivered():
        table, order, visits = work._solve(jobs, cache)
        return table, order, visits, visits, 0

    return dict(retained=delivered, ordinary=lambda: _kernel(jobs, cache, False),
                cold=lambda: _kernel(jobs, [], False), filtered=lambda: _kernel(jobs, cache, True),
                filtered_cold=lambda: _kernel(jobs, [], True), dispatch=lambda: _dispatch(first, jobs))


def _validate(origin, first, second):
    # Verification independently enumerates all ordered prefixes, including cache entries.
    if not work.verify(origin, 2, first, second):
        raise ValueError("unverified linked results")
    if work.verify(origin, 1, {}, dict(first, loss=first["loss"] + 1)):
        raise ValueError("negative control accepted")


def _prefixes(jobs):
    """Nonempty ordered prefixes visited by one independent enumeration."""
    count = 0
    for n in range(1, len(jobs) + 1):
        count = n * (1 + count)
    return count


def _costs(first, second):
    # Reconciliation only. The ledger establishes actual acceptance and payment.
    gross = [9, 10]
    items = dict(setup=[1, 0], execution=[1, 3], recovery=[1, 1], exit=[1, 1],
                 review=[0, 0], fees=[0, 0])
    charges = [sum(row) for row in zip(*items.values())]
    net = [amount - cost for amount, cost in zip(gross, charges)]
    return dict(gross=gross, charges=charges, net=net, aggregate_net=sum(net), reinvested=charges[1],
                **items, reserved_before=[[sum(gross), charges[0]], [gross[1], charges[1]]],
                before_investment=[gross[1], 0], reserved_after=[0, 0],
                basis="Fixed TEST packages include all work, correction and exit. No additional posting.",
                rights="Provider retains table. Customer receives output. Existing claims survive.",
                discovery_transitions=first["transitions"], delivery_transitions=second["transitions"],
                rejected_transitions=first["transitions"], rejected_extra_TEST=0,
                implementation_cells=len(first["retained"]), retained_cells=len(second["retained"]),
                prefixes_per_review=[_prefixes(r["jobs"]) for r in (first, second)],
                maintenance="Revalidate every retained subset before use. No ongoing service.",
                limits="No external price for code, storage, validation or failure. No field cost inference.")


def study(origin, first, second):
    """Compare measured computation separately from contract consideration."""
    _validate(origin, first, second)
    runs = _runs(first, second)
    arms = {"dispatch": runs.pop("dispatch")()}
    for name, execute in runs.items():
        table, order, visits, evaluated, checks = execute()
        if table != second["retained"] or order != second["order"]:
            raise ValueError("exact control disagrees with exhaustive replay")
        warm = name not in ("cold", "filtered_cold")
        arms[name] = dict(loss=table[-1], order=order, exact=True, transitions=visits,
                          reused_states=len(first["retained"]) - 1 if warm else 0,
                          evaluated=evaluated, checks=checks, units=visits + 5 * evaluated + checks)

    ordinary, retained, cold = (arms[n] for n in ("ordinary", "retained", "cold"))
    filtered, ablated = arms["filtered"], arms["filtered_cold"]
    dispatch = arms["dispatch"]
    if work._check_loss(second["jobs"], dispatch["order"]) != dispatch["loss"]:
        raise ValueError("dispatch score mismatch")
    warm_gain = ordinary["units"] - filtered["units"]
    cold_gain = cold["units"] - ablated["units"]
    delta = dict(cold_saved=cold["transitions"] - retained["transitions"],
                 ordinary_saved=ordinary["transitions"] - retained["transitions"],
                 ordinary_loss_gain=ordinary["loss"] - retained["loss"],
                 dispatch_loss_gain=dispatch["loss"] - retained["loss"],
                 filter_saved=ordinary["evaluated"] - filtered["evaluated"],
                 net_saved=warm_gain, cold_filter_saved=cold_gain,
                 filtered_cold_saved=ablated["units"] - filtered["units"],
                 interaction=warm_gain - cold_gain)

    # Same outage exposure applied to every fixed schedule. Also test a ready fallback.
    delay = sum(j[0] for j in second["jobs"])
    stressed = {k: work._check_loss(second["jobs"], v["order"], delay) for k, v in arms.items()}
    adverse = dict(delay=delay, losses=stressed, ready_dispatch=dispatch["loss"],
                   decision="use fallback" if stressed["filtered"] >= dispatch["loss"] else "review")
    costs = _costs(first, second)
    no_demand = dict(new_orders=0, new_TEST=0, decision="stop",
                     after_first=dict(accrued=costs["gross"][0], costs=costs["charges"][0],
                                      release=costs["before_investment"][:], reinvested=0))
    return dict(scope="One fresh eight-job TEST batch. Same jobs, objective and maximum resources.",
                input=second["input"], arms=arms, delta=delta, costs=costs, adverse=adverse,
                units="One prefix lookup, five penalty operations per evaluation and every bound check.",
                exclusions="Kernel only. Dispatch uses schedule evaluations. Timing and TEST are separate.",
                finding="lower modeled warm work" if warm_gain > 0 else "no lower modeled warm work",
                no_demand=no_demand, recommendation="hold", rsi=False, external_value=False,
                reason="Ordinary reuse matches delivery. One ablation cannot justify further spending.")


def timing(origin, first, second):
    """Interleaved local medians, including reconstruction. Never part of signed evidence."""
    _validate(origin, first, second)
    runs = _runs(first, second)
    samples = {name: [] for name in runs}
    names = list(runs)
    for i in range(len(names)):
        for name in names[i:] + names[:i]:
            start = perf_counter_ns()
            runs[name]()
            samples[name].append(perf_counter_ns() - start)
    return dict(units="ns", trials=len(names), arms={k: int(median(v)) for k, v in samples.items()},
                scope="Local solver runs including reconstruction, excluding validation and settlement.")
