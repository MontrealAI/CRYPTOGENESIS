"""Observer for the private #184 long-window driver. No keys, launch or authority.

Enter observe() around the existing installed arm.main() after tail_clocks.install().
Take a separate reservation and custody decision before running an actual arm.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
from threading import get_native_id
from time import monotonic_ns

PLAN = '7a8a96d727151180cf312122e69d96d1a1b0d3cb34fb24e6cad9abcbdcb6d024'
SOURCE = '545e40fd3f4d51c6149e15fef5b368d188bb002040e135b40c10288079c3b36d'
CLOCK = '75f34cacfa1c26765741d37856da8d8e4a0d7a6de82354356e4730c570f8b7d6'
BUDGET = [7, 8]


def check(ok, what):
    if not ok:
        raise ValueError(what)


def selection(ordinal):
    raw = Path(__file__).with_name('placement.json').read_bytes()
    check(sha256(raw).hexdigest() == PLAN, 'registration changed')
    plan = json.loads(raw)
    check(type(ordinal) is int and 1 <= ordinal <= plan['arms'], 'unknown trial')
    group, pos = divmod(ordinal-1, 3)
    cell = plan['order'][group]
    key = cell['order'][pos]
    return dict(cell, ordinal=ordinal, build=key, wheel=plan['wheels'][key])


def capture(groups):
    """Keep leaf and each visible ancestor separate. Their counters can overlap."""
    report = []
    for group in groups:
        values = {k:int(v) for k,v in (line.split() for line in (group/'cpu.stat').read_text().splitlines())
                  if k in ('usage_usec', 'nr_periods', 'nr_throttled','throttled_usec')}
        check(all(k in values for k in ('usage_usec','nr_throttled','throttled_usec')), 'no throttle data')
        report.append(dict(values, inode=group.stat().st_ino, quota=(group/'cpu.max').read_text().strip()))
    return dict(at_ns=monotonic_ns(), levels=report)


def hierarchy():
    # Unified cgroup v2. Abort on hidden counters or ambiguous namespace.
    base = Path('/sys/fs/cgroup')
    line, = Path('/proc/self/cgroup').read_text().splitlines()
    check(line.startswith('0::/') and '..' not in Path(line[3:]).parts,'unresolved cgroup')
    leaf = (base/line[4:]).resolve(strict=True)
    check(base in leaf.parents, 'need dedicated visible leaf')
    levels = [leaf]
    while levels[-1].parent != base:
        levels.append(levels[-1].parent)
    capture(levels)
    return levels


def diff(a,b):
    check(a['at_ns'] <= b['at_ns'] and a['levels'], 'clock or cgroup absent')
    deltas = []
    for old,new in zip(a['levels'],b['levels'],strict=True):
        check((old['inode'],old['quota']) == (new['inode'],new['quota']), 'cgroup changed')
        v = {k:new[k]-old[k] for k in ('usage_usec','nr_throttled','throttled_usec')}
        check(min(v.values()) >= 0, 'counters reset')
        deltas.append(v)
    return deltas


class Workers:
    """Two stable worker roles. Slot, signer, parent and result order never change."""
    def __init__(self, arm, spec, sample, records):
        self.arm, self.spec, self.sample, self.records = arm, spec, sample, records
        self.stack = ExitStack()
        self.ids = {}

    def __enter__(self):
        check(self.arm.CPUS == BUDGET and set(BUDGET)==os.sched_getaffinity(0),'affinity budget')
        check(sorted(self.spec['slot_to_lane']) == [0,1] and
              sorted(self.spec['slot_to_cpu']) == BUDGET, 'bad assignment')
        self.workers = [self.stack.enter_context(ThreadPoolExecutor(max_workers=1)) for _ in range(2)]
        # The plan contains the unchanged budget. During service, the original
        # drive and the helper share this same per-slot placement array.
        self.arm.CPUS[:] = self.spec['slot_to_cpu']
        return self

    def __exit__(self,*exc):
        try:
            self.stack.close()
        finally:
            self.arm.CPUS[:] = BUDGET

    def map(self, drive, slots):
        check(list(slots)==[0,1], 'expected two local lanes')
        before = self.sample()
        def invoke(lane):
            slot = self.spec['slot_to_lane'].index(lane)
            tid = get_native_id()
            check(self.ids.setdefault(lane,tid)==tid, 'worker replaced')
            return drive(slot)
        jobs = [worker.submit(invoke, lane) for lane,worker in enumerate(self.workers)]
        result = [jobs[lane].result() for lane in self.spec['slot_to_lane']]
        after = self.sample()
        check(len(set(self.ids.values()))==2, 'lanes shared')
        self.records.append(dict(wave=len(self.records),before=before,after=after,
                                 throttle=diff(before,after),workers=dict(self.ids)))
        return result


@contextmanager
def observe(clocks, ordinal, argv, destination):
    arm = clocks.arm
    spec = selection(ordinal)
    for module,expected in [(clocks,CLOCK),(arm,SOURCE)]:
        check(sha256(Path(module.__file__).read_bytes()).hexdigest()==expected,'script drift')
    _,profile,mode,output,wheel,pin = argv
    check((profile,mode,pin) == (spec['profile'],'A' if spec['build']=='A' else 'B',spec['wheel']),
          'arm mismatch')
    check(sha256(Path(wheel).read_bytes()).hexdigest()==pin, 'wheel mismatch')
    groups = hierarchy()
    records, actual = [], []
    def sample():
        return capture(groups)
    original, factory = arm.lane, arm.ThreadPoolExecutor
    def worker_pool(max_workers):
        check(max_workers==2,'unexpected pool')
        return Workers(arm,spec,sample,records)
    def lane(offers,peers,relay,gate,start,tick,name):
        slot, = {o['src'] for o in offers}
        check(peers[slot].cores is arm.CPUS and name==profile and
              set(os.sched_getaffinity(0))=={spec['slot_to_cpu'][slot]},'placement drift')
        actual.append(dict(wave=tick,thread=get_native_id(),slot=slot,cpu=arm.CPUS[slot]))
        return original(offers,peers,relay,gate,start,tick,name)
    before = sample()
    with Path(destination).open('x') as out:
        ok = False
        arm.lane, arm.ThreadPoolExecutor = lane, worker_pool
        try:
            yield
            raw = Path(output)/'raw'/(profile+'-'+mode)
            plan = json.loads((raw/'plan.json').read_bytes())
            ref = {k:plan[k] for k in ('profile','registered','offers','limits','step')}
            check(sha256(json.dumps(ref,sort_keys=True,separators=(',',':')).encode()).hexdigest()
                  == spec['input_sha256'], 'workload drift')
            check(len(records)==spec['seconds']//6 and 2*len(records)==len(actual),'incomplete waves')
            check({(p['wave'],p['slot']) for p in actual} ==
                  {(w,i) for w in range(len(records)) for i in (0,1)},'incomplete placement')
            for p in actual:
                line = records[p['wave']]
                check(p['thread']==line['workers'][spec['slot_to_lane'][p['slot']]],'lane mismatch')
            check(groups==hierarchy(), 'changed CPU hierarchy')
            ok = True
        finally:
            arm.lane, arm.ThreadPoolExecutor = original, factory
            after = sample()
            json.dump(dict(plan=PLAN,trial=spec,observed=actual,waves=records,before=before,after=after,
                           delta=diff(before,after),observation_complete=ok,qualification=False),
                      out,sort_keys=True)
