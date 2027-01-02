"""Independent peak-watt comparator for a fixed, validated list of admitted jobs."""


def minimum(samples, jobs, start, minutes) -> int:
    """Minimize the maximum combined demand during jobs, keeping their order."""
    stop = start + minutes

    def earliest(limit):
        # Earliest completion cannot remove any placement for a later job.
        # Each probe scans the original rows once at most, with no time table.
        free = peak = 0
        for job in jobs:
            load, size = job['load_watts'], job['duration']
            threshold = limit - load if limit is not None else None
            first = max(free, job['ready'])
            if minutes and first < stop and first + size > start:
                first = stop
            high = 0
            for t in range(first, job['deadline']):
                watts = samples[t]
                if watts is None or start <= t < stop or (threshold is not None and watts > threshold):
                    first, high = t + 1, 0
                    continue
                if watts > high:
                    high = watts
                if t + 1 - first == size:
                    free = t + 1
                    peak = max(peak, high + load)
                    break
            else:
                return None
        return peak

    # Any attained peak is an upper bound, including the first uncapped plan.
    high = earliest(None)
    if high is None:
        raise ValueError('no feasible schedule for the admitted jobs')
    low = max(job['load_watts'] for job in jobs)
    while low < high:
        mid = (low + high) // 2
        attained = earliest(mid)
        if attained is None:
            low = mid + 1
        else:
            high = attained
    return high
