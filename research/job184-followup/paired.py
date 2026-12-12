"""Replay existing observation tables and pin a prospective placement crossover. No dispatch."""
import csv
import json
import math
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import sys

ROOT = Path(__file__).resolve().parents[2] / 'scripts/scale_test/receipts/tail-traces'
PIN = 'ced6f9548ffe5af097fb2b6757442b1585b82d632059739e2b1d03b8d58e8f08'
LONG = ('control', 'extended1', 'extended2')
METRICS = ('queue dispatch prepare permit exclusive inclusive block runnable producer_cpu '
           'helper_cpu journal journal_cpu journal_commit_union journal_commit_cpu '
           'to_proof to_readback relay_wait relay_fetch publish_union '
           'ml_sign_union ml_sign_cpu slh_sign_union slh_sign_cpu ml_verify_union ml_verify_cpu '
           'slh_verify_union slh_verify_cpu ml_external_cpu slh_external_cpu '
           'ml_memo_cpu slh_memo_cpu').split()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def quantiles(seq):
    a = sorted(seq)
    return dict(n=len(a), total=sum(a), maximum=a[-1],
                **{f'p{p}': a[math.ceil(p*len(a)/100)-1] for p in (50, 95, 99)})


def write(file, data):
    with file.open('x') as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write('\n')


def counters(info):
    start, end = info['start']['before'], info['finish']['after']
    out = {}
    for core, v0, v1 in zip([7, 8], start['cpu'], end['cpu'], strict=True):
        a, b = v0.split(), v1.split()
        check(a[0] == b[0] == 'cpu'+str(core), 'CPU names')
        delta = [int(y)-int(x) for x,y in zip(a[1:9], b[1:9], strict=True)]
        # Guest time is already included in user and nice. Show steal separately.
        busy = sum(delta[:3])+sum(delta[5:7])
        check(min(delta) >= 0 and sum(delta) > 0, 'counter reset')
        out[str(core)] = dict(delta_ticks=delta, busy_share=busy/sum(delta),
                              steal_share=delta[7]/sum(delta))
    return dict(host_cpu=out, observed_ns=end['monotonic_ns']-start['monotonic_ns'],
                cgroup_throttled_usec=None)


def replay(dest):
    raw = (ROOT/'inventory.json').read_bytes()
    check(digest(raw) == PIN, 'evidence root')
    for name, pin in json.loads(raw).items():
        check(Path(name).name == name and digest((ROOT/name).read_bytes()) == pin, name)
    config = json.loads((ROOT/'inputs.json').read_bytes())
    host = json.loads((ROOT/'headroom.json').read_bytes())
    with (ROOT/'critical-path-ns.csv').open() as f:
        rows = list(csv.DictReader(f))
    with (ROOT/'arms.csv').open() as f:
        arms = {x['arm']: x for x in csv.DictReader(f)}
    high = Counter()
    comparison = {}
    by_arm = {}
    plans = {}
    for name, arm in arms.items():
        profile, key = name.split('-')
        sample = [r for r in rows if r['arm'] == name]
        check(len(sample) == int(arm['blocks']), 'stage count')
        with ZipFile(ROOT/(name+'.zip')) as z:
            plan = json.loads(z.read(next(k for k in z.namelist() if k.endswith('/plan.json'))))
            check(plan['wheel'] == config['wheels'][key] and plan['cpus'] == [7,8], 'arm pin')
            check(plan['code'] == config['unchanged'], 'source changed')
            pin = {k:plan[k] for k in ('profile','registered','offers','limits','step')}
            signature = digest(json.dumps(pin, separators=(',',':'), sort_keys=True).encode())
            check(plans.setdefault(plan['profile'], signature) == signature, 'unequal inputs')
            # Match to the actual tick journal (including helper changes), not row order.
            ticks = {}
            for path in z.namelist():
                if '/tick-' not in path:
                    continue
                for lane, paid in json.loads(z.read(path)):
                    for stage in lane:
                        idx = (stage['slot'],stage['height'])
                        check(idx not in ticks, 'duplicate tick')
                        ticks[idx] = stage
        lanes = {}
        for r in sample:
            slot = int(r['slot'])
            t = ticks.pop((slot,int(r['height'])))
            check(r['phase'] == t['phase'] and int(r['wave']) == t['wave']
                  and str(t['helper']) == r['helper'] and int(r['width']) == len(t['jobs'])
                  and t['producer_runnable_ns'] == int(r['runnable'])
                  and int(r['inclusive']) == t['seal'] - min(i['ready'] for i in t['items'])
                  and int(r['block']) == t['block_ns']
                  and int(r['queue']) + int(r['exclusive']) == int(r['inclusive']), 'timing mismatch')
            if int(r['runnable']) >= 300_000_000:
                high[f'{name}/slot{slot}'] += 1
            if profile in LONG and key in 'BD':
                idx = (profile,slot,t['wave'],t['phase'],t['height'],tuple(t['jobs']))
                pair = comparison.setdefault(idx,{})
                check(key not in pair, 'duplicate pair')
                pair[key] = r
        check(not ticks, 'missing tick')
        for slot in (0,1):
            data = [r for r in sample if int(r['slot']) == slot]
            if data:
                lanes[slot] = dict(cpu=None if profile.startswith('sparse') else 7+slot,
                    inclusive_misses=sum(int(r['inclusive'])>750_000_000 for r in data),
                    block_misses=sum(int(r['block'])>750_000_000 for r in data),
                    ge_300ms=sum(int(r['runnable'])>=300_000_000 for r in data),
                    ns={k:quantiles(int(r[k]) for r in data) for k in METRICS})
        by_arm[name] = dict(**counters(host[name]), lanes=lanes, original=arm)
    check(len(rows)==3376 and len(comparison)==680, 'unexpected cohort')
    report = []
    for (profile,slot,wave,phase,height,jobs), pair in sorted(comparison.items()):
        check(set(pair)=={'B','D'},'unmatched')
        r = dict(profile=profile,slot=slot,cpu=7+slot,wave=wave,phase=phase,
                 height=height,jobs='|'.join(jobs),same_helper=pair['B']['helper']==pair['D']['helper'])
        for k in 'BD':
            row = pair[k]
            r[k+'_helper'] = row['helper']
            r[k+'_inclusive_miss'] = int(row['inclusive'])>750_000_000
            r[k+'_block_miss'] = int(row['block'])>750_000_000
            r.update({k+'_'+f:int(row[f]) for f in METRICS})
        report.append(r)
    with (dest/'matched-ns.csv').open('x',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=report[0].keys(),lineterminator='\n')
        writer.writeheader()
        writer.writerows(report)
    misses = [r for r in report if r['D_inclusive_miss']]
    check(len(misses)==7 and sum(r['D_block_miss'] for r in report)==2 and
          not any(r['B_inclusive_miss'] for r in report), 'different failure')
    write(dest/'diagnosis.json',dict(inventory=PIN, fresh_runs=0, placement_cause='unresolved',
        matched=len(report), same_helper=sum(r['same_helper'] for r in report),
        slow_by_arm_slot=high, missed_pairs_ns=misses, arms=by_arm))
    return config, plans


def register(config, pins):
    # Four cells separate first/second worker and physical CPU independently.
    # Reverse order across the two off-diagonal cells. Balance B/D order
    # within each CPU and each lane, separately for each registered trace.
    cells = [(0,0),(1,1),(1,0),(0,1)]
    forward = ('ABD','BDA','DAB')
    order = []
    for n, (lane, place) in enumerate(cells):
        for k in range(3):
            seed = (k+n)%3
            profile = LONG[seed]
            builds = forward[seed]
            if lane != place:
                builds = builds[::-1]
            order.append(dict(repeat=n+1,profile=profile,order=builds,
                              input_sha256=pins[profile],seconds=[120,144,144][seed],
                              slot_to_lane=[lane,1-lane],slot_to_cpu=[7+place,8-place]))
    return dict(arms=36, new_runs=0, dispatch=False, purpose='diagnosis only', inventory=PIN,
                block_ns=750_000_000, inclusive_ns=750_000_000, job_ns=10_000_000_000,
                recover_ns=30_000_000_000, wheels=config['wheels'], fault=config['fault'],
                guards=config['guards'], reference=config['registration'], order=order)


if __name__ == '__main__':
    target = Path(sys.argv[1])
    target.mkdir(exist_ok=True)
    write(target/'placement.json', register(*replay(target)))
