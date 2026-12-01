"""Independently check finite benchmark accounting and cost comparisons."""

from argparse import ArgumentParser
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import json
from time import perf_counter_ns, process_time_ns

from .codec import canonical, loads
from .continuity_research import NAME
from .research_storage import HEX, read_bounded, sha256


SCHEMA = "cryptogenesis.cost-coverage.v1"
LIMIT = 32 * 1024
ARMS = ("candidate", "reference")


@dataclass(frozen=True)
class Arm:
    components: tuple
    bounds: tuple
    meters: tuple


def _object(data, fields, label):
    if type(data) is not dict or data.keys() != set(fields):
        raise ValueError(f"invalid {label} fields")


def _name(value):
    return type(value) is str and NAME.fullmatch(value) is not None


def _interval(value, limit, *, missing=False):
    if type(value) is list and len(value) == 2:
        low, high = value
        if (type(low) is int and 0 <= low <= limit
                and (missing and high is None or type(high) is int and low <= high <= limit)):
            return low, high
    raise ValueError("invalid inclusive accounting interval")


def _arm(raw):
    _object(raw, ("components", "meters"), "accounting arm")
    components, meters = raw["components"], raw["meters"]
    if (type(components) is not dict or not 1 <= len(components) <= 8 or not all(map(_name, components))
            or type(meters) is not list or not 0 <= len(meters) <= 8):
        raise ValueError("accounting envelope exceeded")
    names = tuple(sorted(components))
    indexes = {name: index for index, name in enumerate(names)}
    bounds = tuple(_interval(components[name], 24, missing=True) for name in names)
    rows = []
    for meter in meters:
        _object(meter, ("items", "range"), "meter")
        terms = meter["items"]
        if (type(terms) is not list or not terms or any(not _name(term) or term not in indexes for term in terms)
                or len(terms) != len(set(terms))):
            raise ValueError("each meter must name distinct exclusive work components")
        rows.append((tuple(sorted(indexes[term] for term in terms)), _interval(meter["range"], 192)))
    return Arm(names, bounds, tuple(rows))


def read_case(path, expected):
    raw = read_bounded(Path(path), LIMIT)
    if type(expected) is not str or HEX.fullmatch(expected) is None or sha256(raw) != expected:
        raise ValueError("accounting input disagrees with the independently supplied SHA-256")
    data = loads(raw)
    _object(data, ("schema", "arms"), "accounting case")
    if data["schema"] != SCHEMA:
        raise ValueError("unsupported accounting schema")
    _object(data["arms"], ARMS, "accounting case arms")
    return {name: _arm(data["arms"][name]) for name in ARMS}


def summary(lower, upper):
    return {"status": "inconsistent" if lower is None else "unbounded" if upper is None else "bounded",
            "minimum": lower, "maximum": upper}


def verdict(arms):
    candidate, reference = (arms[name] for name in ARMS)
    if candidate["minimum"] is None or reference["minimum"] is None:
        return "insufficient"
    if candidate["maximum"] is not None and candidate["maximum"] < reference["minimum"]:
        return "candidate-cheaper"
    if reference["maximum"] is not None and reference["maximum"] < candidate["minimum"]:
        return "reference-cheaper"
    if candidate["minimum"] == candidate["maximum"] == reference["minimum"] == reference["maximum"]:
        return "tied"
    return "insufficient"


def exact_arm(arm):
    """Conventional interval propagation with exact dichotomous branch-and-bound."""
    ceilings = {index: min(high for terms, (_lo, high) in arm.meters if index in terms)
                for index in {index for terms, _bounds in arm.meters for index in terms}}
    unbounded = any(high is None and index not in ceilings for index, (_lo, high) in enumerate(arm.bounds))
    normalized = []
    for index, (low, high) in enumerate(arm.bounds):
        if high is None:
            high = ceilings.get(index, low)
        normalized.append((low, min(high, ceilings.get(index, high))))
    normalized = tuple(normalized)
    visits = 0

    @lru_cache(maxsize=65536)
    def tighten(box):
        low, high = [list(values) for values in zip(*box, strict=True)]
        changed = True
        while changed:
            if any(left > right for left, right in zip(low, high, strict=True)):
                return None
            changed = False
            for terms, (target_low, target_high) in arm.meters:
                lo, hi = sum(low[index] for index in terms), sum(high[index] for index in terms)
                if lo > target_high or hi < target_low:
                    return None
                for index in terms:
                    floor, cap = max(low[index], target_low - (hi - high[index])), min(high[index], target_high - (lo - low[index]))
                    if floor > cap:
                        return None
                    if (floor, cap) != (low[index], high[index]):
                        low[index], high[index] = floor, cap
                        changed = True
                        # Recompute the row sums before applying another variable's bounds.
                        lo, hi = sum(low[term] for term in terms), sum(high[term] for term in terms)
        return tuple(zip(low, high, strict=True))

    def extremum(descending):
        nonlocal visits
        best = None
        pending = [normalized]
        while pending:
            visits += 1
            box = tighten(pending.pop())
            if box is None:
                continue
            values = tuple(bounds[descending] for bounds in box)
            total = sum(values)
            if best is not None and (total <= best if descending else total >= best):
                continue
            bad = [(terms, bounds) for terms, bounds in arm.meters
                   if not bounds[0] <= sum(values[index] for index in terms) <= bounds[1]]
            if not bad:
                best = total
                continue
            terms, _range = bad[0]
            index = max(terms, key=lambda current: box[current][1] - box[current][0])
            low, high = box[index]
            if low == high:
                continue
            middle = (low + high) // 2
            left, right = (*box[:index], (low, middle), *box[index + 1:]), (*box[:index], (middle + 1, high), *box[index + 1:])
            pending.extend((left, right) if descending else (right, left))
        return best

    minimum = extremum(False)
    maximum = None if unbounded or minimum is None else extremum(True)
    return summary(minimum, maximum), {"method": "interval-branch-and-bound", "visited_boxes": visits}


def solve(case, arm_solver=exact_arm):
    solved = {name: arm_solver(arm) for name, arm in case.items()}
    totals = {name: row[0] for name, row in solved.items()}
    return {"arms": totals, "verdict": verdict(totals)}, {name: row[1] for name, row in solved.items()}


def verify(case, proposed):
    wall, cpu = perf_counter_ns(), process_time_ns()
    reference, counts = solve(case)
    if canonical(reference) != canonical(proposed):
        raise ValueError("cost ranges or verdict disagree with the independent exact verifier")
    return {"verified": True, "result_sha256": sha256(canonical(proposed)), "counters": counts,
            "process_cpu_ns": process_time_ns() - cpu, "elapsed_ns": perf_counter_ns() - wall,
            "scope": "exclusive component and inclusive meter constraints as supplied", "approval_authority": False}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--proposed", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        case = read_case(args.input, args.expected_sha256)
        report = verify(case, loads(read_bounded(args.proposed, LIMIT)))
    except (OSError, ValueError) as error:
        parser.exit(1, f"cost coverage review: {error}\n")
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
