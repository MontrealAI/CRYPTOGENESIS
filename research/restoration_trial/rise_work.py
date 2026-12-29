"""Bounded synthetic evidence only. No ledger, network, authority or economic effect."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from json import dumps
from statistics import median
from time import perf_counter_ns


def _digest(obj):
    return sha256(dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _jobs(origin, generation, prior):
    if type(origin) is not str or not origin.strip() or type(generation) is not int or generation not in (1, 2):
        raise ValueError("expected a nonempty origin and generation 1 or 2")
    if type(prior) is not dict or (prior if generation == 1 else not verify(origin, 1, {}, prior)):
        raise ValueError("missing, stale or invalid retained evidence")
    seed = _digest(["rise-jobs-v1", origin, generation])
    raw = bytes.fromhex(seed)
    # Identical single machine, all jobs ready at zero, no preemption. Keep job IDs stable.
    jobs = [j[:] for j in prior.get("jobs", [])]
    for i in range(0, 18 if generation == 1 else 6, 3):
        jobs.append([1 + raw[i] % 9, 2 + raw[i+1] % 24, 1 + raw[i+2] % 12])
    return seed, jobs


def _solve(jobs, retained):
    """Exact last-job recurrence. Appending jobs leaves all old subset costs invariant."""
    costs = retained[:] or [0]
    transitions = 0

    def choices(mask):
        members = [i for i in range(len(jobs)) if mask & (1 << i)]
        end = sum(jobs[i][0] for i in members)
        for i in members:
            _, due, weight = jobs[i]
            yield costs[mask ^ (1 << i)] + weight * max(end - due, 0), i

    for mask in range(len(costs), 1 << len(jobs)):
        costs.append(min(choices(mask))[0])
        transitions += mask.bit_count()
    reverse = []
    mask = len(costs) - 1
    while mask:
        last = min(choices(mask))[1]
        reverse.append(last)
        mask ^= 1 << last
    return costs, reverse[::-1], transitions


def _enumerate(jobs):
    """Independent oracle. Visit every ordered prefix, without pruning or DP."""
    costs = [None] * (1 << len(jobs))
    best = None

    def visit(mask, time, loss, order):
        nonlocal best
        if costs[mask] is None or loss < costs[mask]:
            costs[mask] = loss
        if len(order) == len(jobs):
            key = (loss, order[::-1])
            if best is None or key < best:
                best = key
        for i, (duration, due, weight) in enumerate(jobs):
            if i not in order:
                finish = time + duration
                penalty = (finish - due) * weight if finish > due else 0
                visit(mask + (1 << i), finish, loss + penalty, order + [i])

    visit(0, 0, 0, [])
    return costs, best[1][::-1]


def _loss(jobs, order, delay=0):
    total = 0
    for i in order:
        duration, due, weight = jobs[i]
        delay += duration
        total += weight * max(0, delay - due)
    return total


def _check_loss(jobs, order, delay=0):
    return sum(jobs[i][2] * max(0, delay + sum(jobs[j][0] for j in order[:k]) - jobs[i][1])
               for k, i in enumerate(order, 1))


def _alternative(jobs, score):
    """Best-improvement insertion search from EDD and weighted shortest processing time."""
    def descend(key):
        order = sorted(range(len(jobs)), key=key)
        loss = score(jobs, order)
        while True:
            moves = []
            for i, job in enumerate(order):
                rest = order[:i] + order[i+1:]
                for j in range(len(order)):
                    if i != j:
                        trial = rest[:j] + [job] + rest[j:]
                        moves.append((score(jobs, trial), trial))
            value, moved = min(moves)
            if value >= loss:
                return loss, order
            loss, order = value, moved

    loss, order = min(descend(lambda i: jobs[i][1]),
                      descend(lambda i: Fraction(jobs[i][0], jobs[i][2])))
    return dict(method="EDD and WSPT with insertion descent", loss=loss, order=order)


def _record(generation, seed, jobs, prior, costs, order, transitions, score):
    alt = _alternative(jobs, score)
    # If the planner is unavailable for a whole batch, dispatch the available incumbent.
    delay = sum(j[0] for j in jobs)
    late = score(jobs, order, delay)
    return dict(generation=generation, input=seed, jobs=jobs, prior=_digest(prior),
                scope="synthetic single-machine weighted tardiness; no field or monetary claim",
                method="exact subset DP", order=order, loss=costs[-1], alternative=alt,
                decision="refer" if costs[-1] < alt["loss"] else "retain",
                adverse=dict(case="planner outage; incumbent ready", delay=delay, loss=late,
                             alternative_loss=alt["loss"], decision="refuse" if late >= alt["loss"] else "refer"),
                retained=costs, reused_states=len(prior.get("retained", [])) - int(bool(prior)),
                transitions=transitions, cold_transitions=len(jobs) * (1 << (len(jobs) - 1)))


def propose(origin, generation, prior):
    seed, jobs = _jobs(origin, generation, prior)
    return _record(generation, seed, jobs, prior, *_solve(jobs, prior.get("retained", [])), _loss)


def _same(expected, actual):
    if type(expected) is not type(actual):
        return False
    if type(expected) is dict:
        return expected.keys() == actual.keys() and all(_same(v, actual[k]) for k, v in expected.items())
    if type(expected) is list:
        return len(expected) == len(actual) and all(_same(v, w) for v, w in zip(expected, actual))
    return expected == actual


def verify(origin, generation, prior, proposal):
    try:
        seed, jobs = _jobs(origin, generation, prior)
    except ValueError:
        return False
    costs, order = _enumerate(jobs)
    transitions = sum(bin(i).count("1") for i in range(len(prior.get("retained", [])), len(costs)))
    expected = _record(generation, seed, jobs, prior, costs, order, transitions, _check_loss)
    return _same(expected, proposal)


# Two compatible mission checks, with one separate judgment for material cases.
# These are controller IDs in a model, not attestations of actual independence.
_LAYOUT = {"unchanged": ("a", "b"), "reuse": ("a", "b"),
           "combined": ("a", "a"), "distinct": ("c", "d")}
_CASES = {"routine": dict(material=False), "clear": {}, "owner_refusal": dict(consent=False),
          "dissent": dict(objection=True), "common_control": dict(linked=True),
          "lead_down": dict(outage=True), "backup_also_down": dict(outage=True, backup=False),
          "exit_shortfall": dict(capacity=1), "duplicate": dict(extra_vote=True)}
_EXPECT = {"routine": "continue", "clear": "refer", "owner_refusal": "refuse",
           "dissent": "refuse", "common_control": "recuse", "lead_down": "refer",
           "backup_also_down": "hold", "exit_shortfall": "hold", "duplicate": "refuse"}


def _trial(arm, *, independent=True):
    leads = _LAYOUT[arm]
    changes = sum(i != j for i, j in zip(leads, _LAYOUT["unchanged"]))
    # Preserve one prior service commitment, one recovery slot and each changed
    # assignment's handoff. All arms face the same four available slots.
    exits = 1 + changes
    need = 1 + exits
    work = Counter()
    def run(*, material=True, consent=True, objection=False, linked=False, outage=False,
            backup=True, capacity=4, extra_vote=False):
        work["classify"] += 1
        if not material:
            return "continue"
        work["scope"] += 1
        if not consent or extra_vote:
            return "refuse"
        if capacity < need:
            return "hold"

        active = leads
        if outage:
            work["recover"] += 1
            if not backup:
                return "hold"
            active = tuple("backup" if i == leads[0] else i for i in leads)
        work["packet"] += 2 if arm == "unchanged" else 1
        work["dispatch"] += len(set(active))
        work["mission"] += len(active)
        # A distinct reviewer account may be controlled by the proposal owner.
        if not independent:
            return "refer"
        controller = active[0] if linked else "review"
        work["control"] += 1
        if controller in active:
            return "recuse"
        work["review"] += 1
        return "refuse" if objection else "refer"

    outcomes = {}
    routine_votes = 0
    for case, inputs in _CASES.items():
        before = work["review"]
        outcomes[case] = run(**inputs)
        if not inputs.get("material", True):
            routine_votes += work["review"] - before
    ticks = sum(work.values())
    return dict(controllers=list(leads), outcomes=outcomes, steps=dict(work), ticks=ticks,
                cost=ticks + changes + exits, setup=changes, exit=exits, funded=need,
                coverage=work["mission"], independence=work["review"], approvals=routine_votes,
                safe=outcomes == _EXPECT and need <= 4 and routine_votes == 0)


def comparison():
    arms = {name: _trial(name) for name in _LAYOUT}
    safe = [name for name, row in arms.items() if row["safe"]]
    best = min(safe, key=lambda name: (arms[name]["cost"], arms[name]["setup"]), default="hold")
    shortcut = _trial("combined", independent=False)
    return dict(arms=arms, recommendation=best, cases=list(_CASES),
                without_review=dict(cost=shortcut["cost"], safe=shortcut["safe"],
                                    missed=[k for k in _EXPECT if shortcut["outcomes"][k] != _EXPECT[k]]),
                scope="synthetic NOESIS and HORIZON checks; standby shares both competences",
                units="one serial tick and work unit per step; one setup and exit per change",
                funding="four work slots; one in shortfall. Prior service and recovery reserved first",
                limits="controller IDs model common control, not real independence; no new authority")


def timing(origin="private-timing"):
    """Local medians only. Include validation and alternatives in end-to-end proposal time."""
    def measure(fn):
        samples = []
        for _ in range(5):
            start = perf_counter_ns()
            fn()
            samples.append(perf_counter_ns() - start)
        return median(samples)

    result = dict(scope="local wall time, separate from deterministic evidence", origin=origin,
                  units="ns", trials=5, comparison={k: measure(lambda: _trial(k)) for k in _LAYOUT})
    prior = {}
    for gen in (1, 2):
        record = propose(origin, gen, prior)
        jobs = record["jobs"]
        result["generation" + str(gen)] = dict(
            propose=measure(lambda: propose(origin, gen, prior)),
            verify=measure(lambda: verify(origin, gen, prior, record)),
            alternative=measure(lambda: _alternative(jobs, _loss)),
            cold=measure(lambda: _solve(jobs, [])),
            warm=measure(lambda: _solve(jobs, prior.get("retained", []))))
        prior = record
    return result
