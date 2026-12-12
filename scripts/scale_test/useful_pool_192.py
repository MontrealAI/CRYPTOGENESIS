"""One-core fixed-192 rotating TEST diagnostic with payments and funded Jobs.

Use a dedicated installed Python -IB and pin one CPU with taskset. All keys
are temporary. No operators, live pilot, sustained throughput or ranking credit.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns as now, sleep

from cryptogenesis import codec, ledger, native_federation as fed, wallet
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification.deployment_runtime import verify_installation
from qualification.validation_transcendence import require
from sovereign_compute import native

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import busy_192 as busy
from busy_plan import b, S, TOTAL, CASES, MIX
from useful_pool import command, refusal

DUTY = "useful192-v1-duty"
LIMITS = dict(backlog=1, finality_ns=750_000_000, cross_ns=2*S, job_ns=4*S)


def traces(n):
    cursor = Counter()
    for step in range(6):
        seed = f"useful192-v1-{step}"
        k = step % 3 + 1
        kinds = ["cross"]*k + ["local"]*(4-k) + ["job"]*2
        span = (12 if step < 3 else 6)*S
        offers = []
        for i in sorted(range(6), key=lambda j: b.pin([seed, j])):
            kind = kinds[i]
            offers.append(dict(kind=kind, source=cursor[kind] % n, due=len(offers)*span//6))
            cursor[kind] += 1
        yield dict(seed=seed, mix=MIX[k-1], span_ns=span, offers=offers)


def score(trace, events, cpu_ns):
    span = trace["span_ns"]
    require(len(events) == 6 and all({k: row[k] for k in offer} == offer
            for row, offer in zip(events, trace["offers"], strict=True)), "missing or changed offer")
    require(all(0 <= r["due"] <= r["begin"] <= r["end"] and
                len(r["finality"]) == {"local": 1, "cross": 3, "job": 5}[r["kind"]]
                and all(t > 0 for t in r["finality"]) and sum(r["finality"]) <= r["end"]-r["begin"]
                for r in events), "invalid closure or block service time")
    mid = sum(e["due"] < span//2 < e["end"] for e in events)
    late = sum(e["end"] > span for e in events)
    last = {kind: max(e["end"]-e["due"] for e in events if e["kind"] == kind)
            for kind in ("cross", "local", "job")}
    finality = max(max(r["finality"]) for r in events)
    breaches = dict(backlog=late > LIMITS["backlog"], growth=late > mid > 0, cpu=cpu_ns > span,
                    finality=finality > LIMITS["finality_ns"], cross=last["cross"] > LIMITS["cross_ns"],
                    job=last["job"] > LIMITS["job_ns"])
    return dict(mid=mid, late=late, on_time=dict(Counter(e["kind"] for e in events if e["end"] <= span)),
                max_closure_ns=last, max_finality_ns=finality, flags=[k for k, v in breaches.items() if v])


def verify_checkpoint(p, index, identifier):
    """The funded local task compares the producer and relayed native checkpoint."""
    i = p.slot
    head = c.checkpoint(p.chain)
    observed = c.checkpoint(index.history._sources[i])
    require(head == observed, "local and relayed checkpoint disagree")
    job = dict(job=identifier)
    spec = dict(**job, spec=codec.digest("check-public-head-v1", head))
    delivery = dict(**spec, evidence=codec.digest("replayed-public-head-v1", observed))
    review = dict(**delivery, verdict=codec.digest("matched-head-v1", [head, observed]))
    terms = dict(**spec, worker="bob", reviewer="inspector", arbiter="arbiter", amount=15, expires=p.chain.height+12)
    finality = []
    worker = p.chain._state["accounts"]["bob"]["balance"]
    for actor, kind, inputs in (
        ("alice", "job_commission", terms), ("bob", "job_submit", delivery),
        ("inspector", "job_review", dict(**review, approve=True)), ("alice", "job_accept", review),
        ("bob", "job_settle", job)
    ):
        tx = command(p, actor, kind, inputs)
        start = now()
        p.collect(tx, kind)
        finality.append(now()-start)
        index.update(i, p.chain.height)
        row = p.chain._state["compute"]["jobs"][identifier]
        require(row["escrow"] == (0 if kind == "job_settle" else 15), "Job escrow mismatch")
    require(row["status"] == "settled" and row["verdict"] == review["verdict"]
            and p.chain._state["accounts"]["bob"]["balance"] == worker + 9, "unpaid Job")
    refusal(p, command(p, "bob", "job_settle", job), "already resolved")
    return finality


def check(peers, registry, counts):
    n = len(peers)
    result = busy.reconcile([p.chain for p in peers], registry, n+sum(d["cross"] for d in counts))
    for i, p in enumerate(peers):
        jobs, local, out = (counts[i][key] for key in ("job", "local", "cross"))
        state = p.chain._state
        balances = {k: v["balance"] for k, v in state["accounts"].items()}
        rows = state["compute"]["jobs"]
        require(len(rows) == jobs and all(r["status"] == "settled" and r["escrow"] == 0
                and r["amount"] == 15 for r in rows.values()), "missing Job")
        require(balances["alice"] == TOTAL//n - 60 - 48 - 240 - jobs*21 - local*61 - out + counts[i-1]["cross"]
                and balances["bob"] == 48 + jobs*9 + local and balances["inspector"] == 30 - jobs*3
                and balances["arbiter"] == 30 and balances["fees"] == 0
                and sum(v for k, v in balances.items() if k.startswith("payee-")) == 240 + jobs*15 + local*60,
                "owner or fee mismatch")
    return result


def window(trace, peers, index, registry, counts):
    events = []
    cpu, start = b.cpu(), now()
    for j, item in enumerate(trace["offers"]):
        sleep(max(0, (start+item["due"]-now())/S))
        slot, kind = item["source"], item["kind"]
        before, wire, begin = b.cpu(), index.bytes, now()-start
        if kind == "job":
            times = verify_checkpoint(peers[slot], index, f"{trace['seed']}-{j}")
        else:
            times = b.serve(peers, index, kind, slot)
        counts[slot][kind] += 1
        events.append(dict(**item, begin=begin, end=now()-start, finality=times,
                           cpu_ns=b.cpu()-before, relay_bytes=index.bytes-wire))
    sleep(max(0, (start+trace["span_ns"]-now())/S))
    totals = check(peers, registry, counts)
    cost = b.cpu()-cpu
    return dict(**trace, events=events, totals=totals, cpu_ns=cost, wall_ns=now()-start,
                public_bytes=busy.footprint(index.root), **score(trace, events, cost))


def execute(args, root, public, spec, lib):
    cpu, start = b.cpu(), now()
    n = spec.pools
    peers = [busy.Pool(root, lib, spec, i, public) for i in range(n)]
    for p in peers:
        for account in ("inspector", "arbiter"):
            p.keys[account] = wallet.new_keys(p.crypto, ledger.PQ_ONLY_ALGORITHMS)
            p.raw["accounts"][account] = dict(policy=ledger.make_policy(p.keys[account].values()), balance=30)
            p.raw["accounts"]["alice"]["balance"] -= 30
        p.raw["native_compute"] = dict(profile=native.PROFILE, base_fee=3, fuel_price=1)
    require(schedule.unique_members(schedule.membership(p.roles, p.policies, p.records, p.evidence)
            for p in peers) == n*spec.members, "duplicate identity")
    registry, geneses = fed.partition([p.raw for p in peers], rotating=True)
    busy.write(public/"geneses.json", geneses)
    duties = busy.prepare(peers, spec, geneses, DUTY)
    index = busy.Index(public, geneses, peers)
    isolated, opened = busy.connect(peers, index, registry)
    busy.write(args.out/"opening.json", dict(duties=duties, isolated=isolated, opened=opened,
               duplicate_refusals=[p.refused for p in peers], cpu_ns=b.cpu()-cpu, wall_ns=now()-start))
    counts = [Counter() for p in peers]
    for i, trace in enumerate(traces(n)):
        result = window(trace, peers, index, registry, counts)
        busy.write(args.out/f"window-{i}.json", result)
        busy.emit("window", i, result["late"], result["flags"])
    exits = busy.retire(peers, index)
    terminal = check(peers, registry, counts)
    require(all(row == dict(job=12//n, local=12//n, cross=12//n) for row in counts), "unbalanced service")
    tips = [c.checkpoint(p.chain) for p in peers]
    busy.write(public/"order.json", index.order)
    require(index.bytes == sum(p.proof_bytes for p in peers), "relay byte mismatch")
    before = now()
    replay = json.loads(subprocess.check_output([sys.executable, "-IB", str(HERE/"busy_192.py"), "cold", str(public)]))
    recovery = now()-before
    require(replay["checkpoints"] == tips and replay["totals"] == terminal and
            replay["digest"] == index.hashes.hexdigest(), "independent keyless reconstruction failed")
    return dict(recovered=replay, recovery_ns=recovery, terminal=terminal, exits=exits, counts=counts,
                public_bytes=busy.footprint(public), relay_bytes=index.bytes, peak_rss_kib=busy.rss(),
                blocks=len(index.order), cpu_ns=b.cpu()-cpu, wall_ns=now()-start, live_credit=0,
                operators=0, qualification=False, smoke=args.smoke)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--wheel", type=Path, required=True)
    cli.add_argument("--sha256", required=True)
    cli.add_argument("--pools", type=int, required=True, choices=(2, 3, 4))
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--proof-disk", type=Path, required=True)
    cli.add_argument("--smoke", action="store_true", help="2 × 9 offline only")
    args = cli.parse_args()
    os.umask(0o077)
    lib = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    cores = sorted(os.sched_getaffinity(0))
    require(len(cores) == 1 and sys.flags.isolated and sys.flags.dont_write_bytecode, "pin one CPU and use -IB")
    require(b.digest(args.wheel) == args.sha256 and b.digest(lib) == b.PROVIDER, "wheel or provider pin mismatch")
    verify_installation(args.wheel, Path(c.__file__).resolve().parents[1])
    require(shutil.disk_usage(args.proof_disk).free >= 512 << 20, "insufficient temporary space")
    require(not args.smoke or args.pools == 2, "smoke uses two pools")
    spec = b.Screen(args.pools, 9 if args.smoke else dict(CASES)[args.pools])
    args.out.mkdir(mode=0o700)
    busy.write(args.out/"plan.json", dict(scope="Offline signed TEST microbenchmark only",
          shape=vars(spec), wheel=args.sha256, provider=b.PROVIDER, duty_seed=DUTY, limits=LIMITS,
          cpu=cores, supply=TOTAL, smoke=args.smoke, traces=list(traces(args.pools)),
          code={p.name: b.digest(p) for p in (Path(__file__), HERE/"useful_pool.py", HERE/"busy_192.py",
              HERE/"busy_plan.py", HERE/"pool_bench.py", HERE/"rehearsal_control.py")}))
    with TemporaryDirectory(prefix="job-private-") as private, TemporaryDirectory(dir=args.proof_disk) as public:
        report = execute(args, Path(private), Path(public), spec, lib)
        report["evidence_sha256"] = b.pin({p.name:b.digest(p) for p in sorted(args.out.glob("*.json"))})
        busy.write(args.out/"receipt.json", report)
    busy.emit("complete", b.digest(args.out/"receipt.json"))


if __name__ == "__main__":
    main()
