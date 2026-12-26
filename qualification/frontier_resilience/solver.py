"""Exact scheduling with the retained FRONTIER minute index, in memory only."""

from bisect import bisect_right

from qualification import frontier_dispatch as dispatch

DAY = dispatch.parent.MINUTES


def validate(profiles, queue, points, minutes):
    dispatch.validate_queue(queue)
    if type(minutes) is not int or not 0 <= minutes <= DAY:
        raise ValueError('maintenance must last 0 to 1440 whole minutes')
    if (type(points) not in (tuple, list) or len(points) != len(queue['jobs'])
            or any(type(p) is not int or not 1 <= p <= 100 for p in points)):
        raise ValueError('supply one integer priority from 1 to 100 per job')
    if any(queue['import_limit_watts'] - job['load_watts'] not in profiles for job in queue['jobs']):
        raise ValueError('unsupported headroom')


def _jobs(profiles, queue, points):
    for job, value in zip(queue['jobs'], points, strict=True):
        mask = profiles[queue['import_limit_watts'] - job['load_watts']]
        size = job['duration']
        starts = dispatch.bitmap_starts(mask, size)
        starts &= (1 << (job['deadline'] - size + 1)) - (1 << job['ready'])
        if starts:
            yield starts, size, value, job['id']


def _advance(row, starts, size, value):
    """Keep only increases of attainable points as the finish deadline grows."""
    # A later prefix with no more points can never help a subsequent job.
    # Of prefixes free before the first slot only the highest score matters.
    first = (starts & -starts).bit_length() - 1
    i = bisect_right(row, (first + 1,)) - 1
    merged = row.copy()
    for free, score in row[i:]:
        remaining = starts >> free
        if not remaining:
            break
        end = free + (remaining & -remaining).bit_length() - 1 + size
        merged.append((end, score + value))
    merged.sort()
    result = []
    high = -1
    for state in merged:
        if state[1] > high:
            if result and state[0] == result[-1][0]:
                result.pop()
            result.append(state)
            high = state[1]
    return result


def _prefixes(jobs):
    rows = [[(0, 0)]]
    for starts, size, value, _ in jobs:
        rows.append(_advance(rows[-1], starts, size, value))
    return rows


def _cover(intervals, prefix, suffix, horizon):
    """At one job cut, add the scores attainable between two occupied sides."""
    # Prefix finishes at a, reversed suffix finishes at b. The outage can
    # start anywhere in [a, horizon-b]. Stop extending a suffix once a
    # better prefix becomes available, and symmetrically for the other side.
    k = len(suffix) - 1
    for j, (a, left) in enumerate(prefix):
        if a > horizon:
            break
        while suffix[k][0] > horizon - a:
            k -= 1
        stop = prefix[j + 1][0] if j + 1 < len(prefix) else horizon + 1
        while True:
            b, right = suffix[k]
            intervals.append((left + right, a, horizon - b + 1))
            if horizon - b + 1 >= stop or not k:
                break
            k -= 1


def solve(profiles, queue, points, minutes):
    """Scores only. Inputs validated once for all matched solvers by the caller."""
    jobs = list(_jobs(profiles, queue, points))
    rows = _prefixes(jobs)
    best = rows[-1][-1][1]
    if not minutes:
        return best, ()
    horizon = DAY - minutes
    intervals = []
    suffix = [(0, 0)]
    _cover(intervals, rows.pop(), suffix, horizon)
    for starts, size, value, _ in reversed(jobs):
        # Reflect start t to DAY - size - t. Reuse exactly the G1 transition.
        reverse = int(format(starts, f'0{DAY - size + 1}b')[::-1], 2)
        suffix = _advance(suffix, reverse, size, value)
        _cover(intervals, rows.pop(), suffix, horizon)
    # Fill highest scores first. A bit marks each still-unanswered minute.
    curve = [0] * (horizon + 1)
    open_starts = (1 << len(curve)) - 1
    for value, a, end in sorted(intervals, reverse=True):
        new = open_starts & ((1 << end) - (1 << a))
        if not new:
            continue
        open_starts ^= new
        while new:
            start = (new & -new).bit_length() - 1
            raised = new + (1 << start)
            stop = (raised & -raised).bit_length() - 1
            curve[start:stop] = [value] * (stop - start)
            new &= raised
        if not open_starts:
            break
    return best, tuple(curve)


def exclude(profiles, start, minutes):
    allowed = ~(((1 << minutes) - 1) << start)
    return {w: mask & allowed for w, mask in profiles.items()}


def schedule(profiles, queue, points, start=0, minutes=0):
    """Recover an optimal witness from retained prefix rows without a tie oracle."""
    validate(profiles, queue, points, minutes)
    if type(start) is not int or not 0 <= start <= DAY - minutes:
        raise ValueError('maintenance outside day')
    jobs = list(_jobs(exclude(profiles, start, minutes), queue, points))
    rows = _prefixes(jobs)
    end, score = rows.pop()[-1]
    plan = []
    for _, size, value, key in reversed(jobs):
        previous = rows.pop()
        if previous[bisect_right(previous, (end + 1,)) - 1][1] == score:
            continue
        plan.append({'id': key, 'start': end - size, 'end': end})
        end, score = previous[bisect_right(previous, (end - size + 1,)) - 1]
    return plan[::-1]


def verify(samples, queue, points, plan, expected, start=0, minutes=0):
    """Check the actual witness against the raw rows and an independent score."""
    ordered = iter(zip(queue['jobs'], points, strict=True))
    free = score = 0
    for item in plan:
        a, b = item['start'], item['end']
        job, value = next(((j, v) for j, v in ordered if j['id'] == item['id']), (None, 0))
        if (job is None or type(a) is not int or type(b) is not int or a < max(free, job['ready'])
                or b > job['deadline'] or b - a != job['duration'] or b > len(samples)
                or (minutes and a < start + minutes and start < b)
                or any(w is None or w + job['load_watts'] > queue['import_limit_watts'] for w in samples[a:b])):
            raise ValueError('invalid schedule witness')
        free, score = b, score + value
    if score != expected:
        raise ValueError('priority points differ from the optimum')


def recurring(results):
    """One maintenance time across scenarios, allowing a new schedule in each."""
    def objective(t):
        losses = [base - curve[t] for base, curve in results]
        return max(losses), sum(losses), t

    return min(map(objective, range(len(results[0][1]))))
