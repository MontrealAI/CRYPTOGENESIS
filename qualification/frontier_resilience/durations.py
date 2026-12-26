"""Reuse ordered-dispatch frontiers across a batch of maintenance durations."""

from bisect import bisect_left

from . import solver


def _cover(intervals, previous, prefix, suffix, earliest, shortest, longest):
    """Collect feasible (points, first start, exclusive end before duration).

    At a fixed start t and duration m the value at this job cut is
    prefix(t) + suffix(DAY - m - t). Prefix and reversed suffix are increasing
    step functions. Only the earliest cut attaining the optimum is needed.
    """
    for j in range(bisect_left(prefix, (earliest,)), len(prefix)):
        a, left = prefix[j]
        if a > solver.DAY - shortest:
            break
        # An unchanged prefix score is dominated by the preceding cut,
        # whose suffix has one more job available. If equal at a, this
        # holds until the next increase because previous is monotone.
        if previous and previous[bisect_left(previous, (a + 1,)) - 1][1] == left:
            continue
        stop = prefix[j + 1][0] if j + 1 < len(prefix) else solver.DAY + 1
        # A reflected suffix finishing at b fits iff a <= DAY - m - b.
        # Begin at the best suffix that could fit even at the shortest
        # duration. Stop when this one covers the whole remaining prefix
        # step even at the longest duration. All later options score less.
        k = bisect_left(suffix, (solver.DAY - shortest - a + 1,)) - 1
        while k >= 0:
            b, right = suffix[k]
            end = solver.DAY + 1 - b
            intervals.append((left + right, a, end))
            if end - longest >= stop:
                break
            k -= 1


def _shared(profiles, queue, points, shortest, longest):
    jobs = list(solver._jobs(profiles, queue, points))
    rows = solver._prefixes(jobs)
    best = rows[-1][-1][1]
    intervals = []
    suffix = [(0, 0)]
    for starts, size, value, _ in reversed(jobs):
        # Before its earliest finish the last prefix job cannot contribute.
        first = (starts & -starts).bit_length() - 1 + size
        prefix = rows.pop()
        _cover(intervals, rows[-1], prefix, suffix, first, shortest, longest)
        reverse = int(format(starts, f'0{solver.DAY - size + 1}b')[::-1], 2)
        suffix = solver._advance(suffix, reverse, size, value)
    _cover(intervals, None, rows[0], suffix, 0, shortest, longest)
    intervals.sort(reverse=True)
    return best, intervals


def _project(intervals, minutes):
    """Each feasible pair covers [a, end - minutes). Highest score wins."""
    curve = [0] * (solver.DAY + 1 - minutes)
    remaining = (1 << len(curve)) - 1
    for value, a, end in intervals:
        stop = end - minutes
        if stop <= a:
            continue
        new = remaining & ((1 << stop) - (1 << a))
        if not new:
            continue
        remaining ^= new
        while new:
            low = new & -new
            start = low.bit_length() - 1
            raised = new + low
            until = (raised & -raised).bit_length() - 1
            curve[start:until] = [value] * (until - start)
            new &= raised
        if not remaining:
            return tuple(curve)
    raise ValueError('incomplete maintenance coverage')


def solve_many(profiles, queue, points, durations):
    """Return (base, curve) per positive duration in input order, on validated jobs."""
    if (type(durations) not in (list, tuple) or not 1 <= len(durations) <= 6
            or any(type(m) is not int or not 1 <= m <= solver.DAY for m in durations)):
        raise ValueError('expected one to six whole-day-bounded positive durations')
    base, intervals = _shared(profiles, queue, points, min(durations), max(durations))
    return tuple((base, _project(intervals, minutes)) for minutes in durations)
