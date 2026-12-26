"""Extra checks of sealed choices, robustness to timing, and forecast errors.

Diagnostic only. Never replace the gate, refit or select a policy here.
"""
from collections import Counter
from fractions import Fraction
import csv
import io

from . import data, experiment as study
from .experiment import CAD, FOLDER, digest, encode, read, require


def compare(saved, repeated):
    """Verify exact reports, forecast matrices, appointment order and requests."""
    canonical = []
    for old, new in zip(saved, repeated, strict=True):
        require(new['node'] == old['node'])
        clone = dict(new, results=[])
        for a, b in zip(old['results'], new['results'], strict=True):
            require(type(b['wall_ns']) is int and b['wall_ns'] > 0 and
                    type(b['cpu_ns']) is int and b['cpu_ns'] >= 0)
            clone['results'].append(dict(b, cpu_ns=a['cpu_ns'], wall_ns=a['wall_ns']))
        require(encode(old) == encode(clone), 'different decision')
        canonical.append(digest(encode(clone)))
    return dict(shifts=len(saved), calls=sum(len(r['results']) for r in saved),
                matches=digest(encode(canonical)))


def timing_check(folder, new):
    saved = study.sealed(folder)
    repeat = study.sealed(new)
    matched = compare(saved, repeat)
    return dict(**matched, second_run=read(new / 'seal.json'),
                samples=[[[p['cpu_ns'], p['wall_ns']] for p in r['results']] for r in repeat])


def check_repeat(folder):
    report = read(folder/'repeat.json')
    records = study.sealed(folder)
    again = []
    for row, times in zip(records, report['samples'], strict=True):
        again.append(dict(row, results=[dict(p, cpu_ns=c, wall_ns=w) for p, (c, w)
                                        in zip(row['results'], times, strict=True)]))
    seal = report['second_run']
    require(seal['registration'] == study.REGISTRATION and seal['core'] == study.CORE)
    require(seal['node'] == records[0]['node'] and all(p['node'] == seal['node'] for p in records))
    require(seal['files'] == study.pins() and seal['schedules'] == 840 and len(seal['weeks']) == 12)
    for week in range(12):
        name = study.filename(week+1)
        require(digest(encode(again[week*7:week*7+7])+b'\n') == seal['weeks'][name])
    require(compare(records, again) == {k:report[k] for k in ('shifts', 'calls', 'matches')})
    return again


def verify_forecasts(records, summary):
    """Use CSV observations and rational errors, independent of study.predictions."""
    def rows(name):
        return list(csv.DictReader(io.StringIO((data.DATA/name).read_text('ascii'))))
    outcomes = {r['id']: r for r in rows('outcomes.csv')}
    meter = [int(r['watts']) for r in rows('homeh.csv')]
    for name, days in study.GROUPS.items():
        group = [r for r in records if r['d'] in days]
        for index, model in enumerate(study.MODELS):
            expected = summary['cohorts'][name]['predictions'][model]
            jobs = [j for r in group for j in r['jobs']]
            loss = sum((int(outcomes[j[0]]['status'] == '1') - Fraction(j[index+1][2], 1000))**2
                       for j in jobs)
            require(loss * 10**6 == expected['brier_millionths_sum'])
            series = {'demand': [(meter[(r['d']-63)*144+48+i], *x[index])
                                 for r in group for i, x in enumerate(r['meter'])]}
            for k, (field, col) in enumerate((('runtime','seconds'), ('power','watts'))):
                series[field] = [(int(outcomes[j[0]][col]), j[index+1][k], j[index+1][k+3]) for j in jobs]
            for field, triples in series.items():
                high = [y-u for y, p, u in triples]
                receipt = dict(n=len(high), covered=len(high)-sum(x > 0 for x in high),
                               absolute=sum(abs(y-p) for y, p, u in triples),
                               pinball10=sum(max(9*x, -x) for x in high),
                               width=sum(u-p for y, p, u in triples))
                require(receipt == expected[field], 'forecast receipt mismatch')


def sensitivities(records, rows, summary, repeat=None):
    """Keep every plan fixed. All amounts are integer multiples of 1/CAD dollars."""
    results = {}
    for cohort, days in study.GROUPS.items():
        group = [r for r in rows if r['d'] in days]
        by = {m:[r for r in group if r['method'] == m] for m in study.ALL}
        def calc(time):
            values = {m:sum(r['net']*10**7-time(r)*1015 for r in batch) for m, batch in by.items()}
            best = max((k for k in study.ALL if k != 'guard'), key=values.get)
            return dict(best=best, net=values, delta=values['guard']-values[best])
        variants = dict(timed=calc(lambda r:r['wall_ns']), free=calc(lambda r:0),
                        cpu=calc(lambda r:r['cpu_ns']), tenfold=calc(lambda r:10*r['wall_ns']))
        if repeat:
            timings = {(p['d'], m['method']):m['wall_ns'] for p in repeat for m in p['results']}
            variants['repeat_elapsed'] = calc(lambda r:0 if r['method']=='idle' else timings[r['d'],r['method']])
        c = summary['cohorts'][cohort]
        require(variants['timed']['delta'] == c['delta']['after_compute'])
        require(variants['timed']['best'] == c['best'])
        actions = Counter(r['kind'] for r in by['guard'])
        risks = {}
        for m, batch in by.items():
            t = c['totals'][m]
            components = dict(completions=t['clean']*CAD, failed_admission=-(t['accepted']-t['clean'])*CAD//5,
                              energy=-t['job_ws']*15*10**7, peak=-t['incremental_peak_sum']*50*36*10**9,
                              maintenance=-t['moved']*CAD//20, computation=-t['wall_ns']*1000,
                              planning_power=-t['wall_ns']*15)
            require(sum(components.values()) == t['after_compute'])
            risks[m] = dict(components=components, shifts_net_negative=sum(study.price(r)<0 for r in batch),
                            worst_shift_net=min(study.price(r) for r in batch),
                            added_excess_days=sum(r['metrics']['added_over_s']>0 for r in batch))
        results[cohort] = dict(timing=variants, guard_choices=dict(actions), detail=risks)
    return results


def build(folder=FOLDER):
    records = study.sealed(folder)
    summary = read(folder/'summary.json')
    verify_forecasts(records, summary)
    saved = read(folder/'interrupted-week-01.json')
    repeated = check_repeat(folder)
    return dict(units_per_cad=CAD, first_week=compare(records[:7], saved),
                cohorts=sensitivities(records, read(folder/'rows.json'), summary, repeated),
                forecast_groups=24, brier_groups=8, reproduced_calls=840)


if __name__ == '__main__':
    result = build()
    require(encode(result) == encode(read(FOLDER/'diagnostics.json')))
    print('PASS · all 24 forecast groups, eight Brier scores, timing variants and 22 cost decompositions')
