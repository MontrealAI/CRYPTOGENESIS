"""Preregistered #184 offline-only open-loop TEST design (7653382500)."""
from hashlib import sha256
from math import ceil
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pool_bench as b
from qualification.validation_transcendence import require

S = 10**9
SPAN = 16*S
TOTAL = 120000
BASE = "31d49d87a15d02700529bea559ac0c620670683b"
SEEDS = ["busy192-v1-"+s for s in "DEF"]
DUTY = "busy192-v1-duty"
MIX = ["local75", "mixed", "cross75"]
# Exact counts per 16 seconds, avoiding rounded periods.
STEPS = [[16,24,32,36,40],[16,20,24,28,32],[16,20,24,28,32]]
CASES = [(2,96),(3,64),(4,48)]
LIMITS = dict(backlog=1, cpu_ns=SPAN, finality_ns=750000000, cross_ns=2*S)


def tasks():
    for level in range(len(STEPS[0])):
        for j,seed in enumerate(SEEDS):
            for pos in range(len(MIX)):
                idx = (j+pos+level) % len(MIX)
                yield MIX[idx], STEPS[idx][level], seed


def offers(n, mix, volume, seed):
    """Matched offer classes and arrival times. Rotate sources independently by class."""
    k = MIX.index(mix)+1
    require(volume%4 == 0 and volume>=4 and seed in SEEDS, "bad trace")
    counters = [0,0]
    start = int(b.pin([seed,mix,volume])[:8],16)%n
    jobs = []
    for j in range(volume//4):
        for v in sorted(range(4), key=lambda x:b.pin([seed,mix,volume,j,x])):
            cross = int(v<k)
            jobs.append(("cross" if cross else "local", (start+counters[cross])%n))
            counters[cross] += 1
    return jobs


def quantile(data, p):
    return sorted(data)[ceil(len(data)*p/100)-1]


def score(w):
    q = w["volume"]
    events = w["events"]
    require(len(events)==q, "missing event")
    cross = [e["end"]-e["due"] for e in events if e["kind"]=="cross"]
    finality = [dt for e in events for dt in e["finality"]]
    mid = sum(x["due"] < SPAN//2 < x["end"] for x in events)
    late = sum(x["end"]>SPAN for x in events)
    why = []
    if late>LIMITS["backlog"]:
        why.append("backlog")
    if late>mid>0:
        why.append("growth")
    if w["cpu_ns"]>LIMITS["cpu_ns"]:
        why.append("CPU")
    if quantile(finality,99)>LIMITS["finality_ns"]:
        why.append("finality")
    if quantile(cross,99)>LIMITS["cross_ns"]:
        why.append("cross")
    return dict(ok=not why, reasons=why, mid=mid, late=late)


def extra(rows):
    """Choose only prespecified lower controls or upper extensions. Never discard failed steps."""
    for mix in MIX:
        ok = {}
        for w in rows:
            if w["mix"]==mix:
                ok.setdefault(w["volume"], []).append(score(w)["ok"])
        if not all(ok[16]):
            for volume in (12,8):
                yield mix,volume
                if all(score(w)["ok"] for w in rows if w["mix"]==mix and w["volume"]==volume):
                    break
        if all(ok[max(ok)]):
            for volume in range(max(ok)+8,65,8):
                yield mix,volume
                if not all(score(w)["ok"] for w in rows if w["mix"]==mix and w["volume"]==volume):
                    break
