"""Independent held-out accounting for one day of fixed TEST appointments."""


def score(plan, actual, meter, cap):
    """Replay [08:00, 16:00) in seconds. Keep failures, delays and partial energy.

    Background is constant over each ten-minute interval. A job adds its mean
    watts over its actual occupied seconds, including any failed attempt.
    The one-hour stop and day end are hard cutoffs. No job retries.
    """
    stop, appointments = plan['stop'], plan['jobs']
    if (type(stop) is not int or not 600 <= stop <= 840 or type(cap) is not int or cap <= 0
            or len(meter) != 144 or any(type(w) is not int or w < 0 for w in meter)):
        raise ValueError('invalid maintenance, capacity or daily background')
    background = meter[48:96]
    totals = dict(accepted=len(appointments), finished=0, failed=0, interrupted=0, late=0,
                  delayed_s=0, core_s=0, job_ws=0, base_ws=600 * sum(background),
                  base_peak=max(background), peak=max(background), active_peak=0, excess_s=0,
                  base_over_s=600 * sum(w > cap for w in background), added_over_s=0, clean=0)
    seen = set()
    planned_end = 480
    free = 60 * planned_end
    for entry in appointments:
        key, a, b = entry['id'], entry['start'], entry['end']
        if (type(key) is not str or key in seen or key not in actual
                or type(a) is not int or type(b) is not int or not planned_end <= a < b <= 960
                or (a < stop + 60 and b > stop)):
            raise ValueError('invalid or repeated appointment')
        seen.add(key)
        planned_end = b
        seconds, watts, status, cores = actual[key]
        if any(type(n) is not int for n in (seconds, watts, status, cores)) or min(watts, cores) < 0:
            raise ValueError('invalid job measurements')

        cutoff = 60 * (stop if a < stop else 960)
        start = min(cutoff, max(free, 60 * a))
        free = min(cutoff, start + max(0, seconds))
        used = free - start
        totals['delayed_s'] += start - 60 * a
        totals['job_ws'] += used * watts
        eligible = status == 1 and seconds > 0 and watts > 0
        if not eligible:
            totals['failed'] += 1
        if seconds > used:
            totals['interrupted' if a < stop else 'late'] += 1
        if not used:
            continue

        # Intersect this execution with the exact half-open meter intervals.
        # A background breach counts in excess_s but never in added_over_s.
        peak = 0
        for k in range(start // 600, (free - 1) // 600 + 1):
            combined = meter[k] + watts
            peak = max(peak, combined)
            if combined > cap:
                overlap = min(free, 600 * (k + 1)) - max(start, 600 * k)
                totals['excess_s'] += overlap
                if meter[k] <= cap:
                    totals['added_over_s'] += overlap
        totals['active_peak'] = max(totals['active_peak'], peak)
        if used == seconds and eligible:
            totals['finished'] += 1
            totals['core_s'] += cores * used
            if peak <= cap:
                totals['clean'] += 1
    totals['peak'] = max(totals['active_peak'], totals['base_peak'])
    return totals


def money(m, tariff, kW, value, penalty):
    """Illustrative net cents times 3,600,000. Only clean completions earn value."""
    if any(type(n) is not int for n in (tariff, kW, value, penalty)):
        raise ValueError('use integer cents for all scenario prices')
    net = value * m['clean'] - penalty * (m['accepted'] - m['clean'])
    added_watts = m['peak'] - m['base_peak']
    return 3_600_000 * net - tariff * m['job_ws'] - 3600 * kW * added_watts
