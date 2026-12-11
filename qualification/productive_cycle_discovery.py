"""Decision analysis and two independently implemented invoice comparisons for TEST."""

from collections import defaultdict
from fractions import Fraction
from itertools import groupby

from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import _identifier, _integer

LIMIT = 1_000
METHODS = ("last-observation", "ordered-join", "grouped-index")


def information(outcomes, test_cost):
    """Compare acting with deferring for a binary test. Each outcome is
    [relative weight, payoff if acting, probability of a positive signal in bps].
    Return exact fractions in the planner's unit. No monetary effects.
    """
    _integer(test_cost, 0, label="test cost")
    if type(outcomes) is not list or not 1 <= len(outcomes) <= 64:
        raise ValueError("need 1 to 64 weighted outcomes")
    mass = total = upper = positive = 0
    for row in outcomes:
        if type(row) is not list or len(row) != 3:
            raise ValueError("malformed outcome")
        weight, payoff, signal = row
        _integer(weight, 1, 10**9, "weight")
        _integer(payoff, -(10**12), 10**12, "payoff")
        _integer(signal, 0, 10_000, "signal bps")
        mass += weight
        total += weight * payoff
        upper += weight * max(0, payoff)
        positive += weight * payoff * signal
    now = Fraction(max(0, total), mass)
    perfect = Fraction(upper, mass)
    tested = Fraction(max(0, positive) + max(0, total * 10_000 - positive), mass * 10_000)
    gain = tested - now - test_cost
    return {"now": str(now), "perfect": str(perfect), "ceiling": str(perfect - now),
            "increment": str(gain), "decision": "experiment" if gain > 0 else "defer"}


def discover(graph, root, known, *, budget=64, withdrawn=()):
    """Search bounded dependency graphs with canonical node IDs. A measured
    prerequisite closes its subtree. Withdrawing it reopens affected ancestors.
    """
    _integer(budget, 1, 256, "question limit")
    if type(graph) is not dict or len(graph) > 256 or root not in graph:
        raise ValueError("invalid dependency graph")
    reverse = defaultdict(set)
    for node, children in graph.items():
        _identifier(node)
        if type(children) is not list or len(children) > 64:
            raise ValueError("invalid dependency list")
        for child in children:
            if _identifier(child) not in graph:
                raise ValueError("unknown prerequisite")
            reverse[child].add(node)
    if not (set(known) | set(withdrawn)) <= graph.keys():
        raise ValueError("unknown observation")
    affected, queue = set(withdrawn), list(withdrawn)
    while queue:
        new = reverse[queue.pop()] - affected
        affected.update(new)
        queue.extend(new)
    supported = set(known) - affected
    seen, cycle, missing, unvisited = set(), set(), set(), set()

    def visit(node, path):
        if node in path:
            cycle.update(path[path.index(node):])
        elif node not in seen:
            if len(seen) >= budget:
                unvisited.add(node)
                return
            seen.add(node)
            if node in supported:
                return
            if not graph[node]:
                missing.add(node)
            for child in sorted(set(graph[node])):
                visit(child, path + [node])

    visit(root, [])
    return {"visited": sorted(seen), "questions": sorted(missing), "cycles": sorted(cycle),
            "unvisited": sorted(unvisited), "invalidated": sorted(affected),
            "resolved": not (missing or cycle or unvisited)}


def _rows(expected, reported):
    if (type(expected) is not list or type(reported) is not list or not expected
            or len(expected) + len(reported) > LIMIT):
        raise ValueError("invoice batch outside the admitted limit")
    for row in expected + reported:
        if type(row) is not list or len(row) != 2:
            raise ValueError("expected [invoice_id, integer amount]")
        _identifier(row[0], "invoice")
        _integer(row[1], 0, label="amount")
    if len(dict(expected)) != len(expected):
        raise ValueError("duplicate authoritative invoices")


def _index(expected, reported, *, overwrite=False):
    groups = defaultdict(list)
    for key, amount in reported:
        groups[key].append(amount)
    issues = {}
    for key in sorted(groups.keys() | expected.keys()):
        values = groups[key]
        if overwrite:
            values = values[-1:]
        flags = []
        if key not in expected:
            flags.append("unexpected")
        if not values:
            flags.append("missing")
        elif len(values) > 1:
            flags.append("duplicate" if len(set(values)) == 1 else "conflict")
        if key in expected and any(v != expected[key] for v in values):
            flags.append("different")
        if flags:
            issues[key] = flags
    return issues


def _join(expected, reported):
    # Group the sorted tagged union, without building the candidate hash index.
    records = [(k, 0, n) for k, n in expected] + [(k, 1, n) for k, n in reported]
    records.sort()
    result = {}
    for key, group in groupby(records, lambda row: row[0]):
        entries = list(group)
        reference = entries[0][1] == 0
        observed = entries[int(reference):]
        flags = [] if reference else ["unexpected"]
        if not observed:
            flags.append("missing")
        elif len(observed) > 1:
            flags.append("conflict" if observed[0][2] != observed[-1][2] else "duplicate")
        if reference and observed and (observed[0][2] != entries[0][2] or observed[-1][2] != entries[0][2]):
            flags.append("different")
        if flags:
            result[key] = flags
    return result


def reconcile(expected, reported, estimates):
    """Compare an ordinary import rule, ordered join and grouped index.

    All method costs are declared estimates, not observed commercial benefits.
    """
    _rows(expected, reported)
    if type(estimates) is not dict or set(estimates) != set(METHODS):
        raise ValueError("price all three alternatives")
    for value in estimates.values():
        _integer(value, 0, label="estimated method cost")
    results = [_index(dict(expected), reported, overwrite=True), _join(expected, reported),
               _index(dict(expected), reported)]
    if results[1] != results[2]:
        raise ValueError("disagreement between ordered join and grouped index")
    options = {method: {"cost": estimates[method], "exact": output == results[1],
                        "output": digest("invoice-result-v1", output)}
               for method, output in zip(METHODS, results)}
    best = min((m for m in METHODS if options[m]["exact"]), key=lambda m: (estimates[m], m))
    return {"alternatives": options, "selected": best, "discrepancies": results[1],
            "inputs": digest("invoice-inputs-v1", [expected, reported])}


def compare_generators(development, transfer):
    """Run a bounded paired ablation on the same method library. Use only
    development outcomes and transfer features for method selection. Penalize a wrong transfer result
    as a failure regardless of its quoted cost.
    """
    def identity(case):
        _rows(case["expected"], case["reported"])
        return canonical([sorted(case["expected"]), sorted(case["reported"])])

    if identity(development) == identity(transfer):
        raise ValueError("transfer case repeats development data")
    frozen = digest("invoice-generation-plan-v1", {"library": list(METHODS),
        "development": development, "transfer": transfer, "metric": "exact-then-declared-cost"})
    if type(transfer["estimates"]) is not dict or set(transfer["estimates"]) != set(METHODS):
        raise ValueError("missing transfer estimates")
    for price in transfer["estimates"].values():
        _integer(price, 0, label="transfer estimate")
    train = reconcile(**development)
    g0 = min(METHODS, key=lambda m: (development["estimates"][m], m))
    g1 = train["selected"]
    # G3 changes the selection policy. The presence of repeated keys can be
    # detected without inspecting the reference answers. Pin both choices
    # before evaluating any method on transfer.
    keys = [k for k, _ in transfer["reported"]]
    repeats = len(set(keys)) < len(keys)
    eligible = [m for m in METHODS if train["alternatives"][m]["exact"]]
    ablation = min(eligible, key=lambda m: (transfer["estimates"][m], m))
    gated = [m for m in eligible if not repeats or m != "last-observation"]
    g3 = min(gated, key=lambda m: (transfer["estimates"][m], m))
    test = reconcile(**transfer)
    arms = {key: {"method": name, **test["alternatives"][name]}
            for key, name in (("G0", g0), ("G2", g1), ("G3", g3), ("G3-ablation", ablation))}
    return {"experiment": frozen, "G1": train["alternatives"], "transfer": arms,
            "invariant_regression": not (arms["G2"]["exact"] and arms["G3"]["exact"]),
            "promotion_authorized": False,
            "scope": "paired examples, declared costs, no independent holdout claim"}
