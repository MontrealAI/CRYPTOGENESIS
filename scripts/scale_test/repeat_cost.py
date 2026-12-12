"""Re-run the pinned linked Job campaign, retaining every public TEST history."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Lock
from time import monotonic_ns as now, sleep, thread_time_ns
from types import SimpleNamespace
from zipfile import ZipFile
import zlib

from cryptogenesis import codec, ledger, native_federation as fed
from qualification import committee_rotation_campaign as c, job_round
from qualification.component_consensus import ComponentCrypto
from qualification.validation_transcendence import require
from sovereign_compute import job_cohort

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import linked_cost as base
from linked_cost import (Journal, S, STEP, audit, b, balance, busy, envelope, io, measure,
                         open_pools, save, stage, trace, useful_regression)

PROFILES = ("control", "extended1", "extended2", "short", "bound")
PROFILE = None


def configure(profile):
    global PROFILE
    require(profile in PROFILES, "unknown schedule")
    PROFILE = profile
    base.select_profile(profile not in ("short", "bound"))
    if profile.startswith("extended"):
        base.WAVES, base.SEED, base.OPENING = 24, "repeat-184-"+profile, 540
        if profile == "extended1":
            base.ORDER = base.LONG[::-1]


def tasks(slot, wave):
    for k, budget, inputs in base.tasks(slot, wave):
        if PROFILE.startswith("extended"):
            budget["expires"] = 300
        yield k, budget, inputs


def extra(rows, paid, score, used, full):
    cutoff = base.WAVES*STEP
    count = sum(e["payout_ns"] <= min(cutoff, e["due_ns"]+base.LIMITS["job_ns"]) for e in paid)
    return dict(on_time=count, rate=count*S/cutoff, cutoff_backlog=len(paid)-score["cutoff"],
                service_cpu_ns_per_on_time=used/count if count else None,
                full_cpu_ns_per_on_time=full/count if count else None,
                admission_ns=base.percentiles([r["admission_ns"] for r in rows]),
                ready_to_seal_ns=base.percentiles([r["ready_to_seal_ns"] for r in rows]),
                stage_ns=base.percentiles([r["stage_ns"] for r in rows]),
                producer_off_cpu_ns=base.percentiles([r["producer_off_cpu_ns"] for r in rows]),
                compressed_relay_bytes=sum(r["relay"]["compressed_bytes"] for r in rows))


def assess(arms):
    results = base.assess(arms)
    for mode, result in results.items():
        a, z = sorted((r for r in arms if r["mode"] == mode), key=lambda r: r["width"])
        reasons = result["flags"]
        for name in ("service_cpu_ns_per_on_time", "full_cpu_ns_per_on_time"):
            if not a["extra"][name] or not z["extra"][name] or z["extra"][name] >= a["extra"][name]:
                reasons.append(name)
        if z["extra"]["on_time"] != 4*base.WAVES:
            reasons.append("incomplete")
        result.update(favorable=not reasons,
                      inclusive_above_750ms=z["extra"]["ready_to_seal_ns"]["maximum"] > base.LIMITS["block_ns"])
    return results


def store_history(public, order, path):
    # Only genesis, causal order and independently replayed public native blocks.
    names = ["geneses.json", "order.json", *(f"{i}-{h}.z" for i, h in order)]
    require(len(set(names)) == len(names), "duplicate public object")
    with ZipFile(path, "x") as stream:
        for name in names:
            stream.write(public/name, name)


def read_item(public, key):
    wall, cpu = now(), thread_time_ns()
    i, h = key
    data = (public/f"{i}-{h}.z").read_bytes()
    item = json.loads(zlib.decompress(data))
    require(item["slot"] == i and item["block"]["body"]["height"] == h, "wrong public object")
    return item["block"], sha256(data).digest(), now()-wall, thread_time_ns()-cpu, len(data)


def cold(public, width):
    # Fresh interpreter, no keys, no warm verifier. Prefetch only one successor.
    # The single writer still verifies all blocks in the original causal order.
    start = now()
    geneses = json.loads((public/"geneses.json").read_bytes())
    order = json.loads((public/"order.json").read_bytes())
    require(len(geneses) == 2 and len(order) == 56 + base.WAVES*20//width, "unexpected cut")
    index = busy.Index(public, geneses)
    row = Counter()
    trace(index.history._backend, row)
    row["open_ns"] = now()-start
    checkpoints = []
    with ThreadPoolExecutor(max_workers=1) if width == 2 else nullcontext() as worker:
        pending = worker.submit(read_item, public, order[0]) if worker else None
        for n, (i, h) in enumerate(order):
            with measure(row, "wait"):
                block, digest, wall, cpu, size = pending.result() if pending else read_item(public, (i, h))
            if worker and n+1 < len(order):
                pending = worker.submit(read_item, public, order[n+1])
            row["read_ns"] += wall
            row["read_cpu_ns"] += cpu
            row["read_bytes"] += size
            section = "opening" if n < 54 else ("exit" if n >= len(order)-2 else "jobs")
            with measure(row, section):
                index.history.append(i, block)
                index.hashes.update(digest)
                if section == "jobs":
                    txs = block["body"]["transactions"]
                    require(len(txs) == width and all(t["body"]["kind"] == "compute" for t in txs),
                            "unmatched service block")
                    payloads = [t["body"]["payload"] for t in txs]
                    checkpoints.append([i, h, index.history._sources[i].tip, digest.hex(),
                                        payloads[0]["action"], [p["input"]["job"] for p in payloads]])
    chains = [index.history._sources[i] for i in range(2)]
    registry = geneses[0][fed.FIELD]["registry"]
    totals = audit([SimpleNamespace(chain=x) for x in chains], registry)
    count = 0
    for i, chain in enumerate(chains):
        for wave in range(base.WAVES):
            for k, budget, inputs in tasks(i, wave):
                job = chain._state["compute"]["jobs"][budget["job"]]
                work = SimpleNamespace(budget=budget, inputs=inputs)
                stage(k, work, "job_submit")
                stage(k, work, "job_review")
                require(job["sponsor"] == f"sponsor-{k}" and
                        all(job[key] == budget[key] for key in ("worker", "reviewer", "arbiter", "amount", "spec"))
                        and all(job[key] == work.verdict[key] for key in ("evidence", "verdict")), "wrong paid Job")
                count += 1
    row["catchup_ns"] = now()-start
    return dict(checkpoints=[c.checkpoint(x) for x in chains], digest=index.hashes.hexdigest(),
                totals=totals, rss_kib=busy.rss(), cpu_ns=b.cpu(), phases=row,
                verified_payouts=count, blocks_sha256=b.pin(sorted(checkpoints)))


def bind_rows(rows):
    return b.pin(sorted([r["slot"], r["height"], r["tip"], r["relay"]["sha256"],
                         r["phase"], r["jobs"]] for r in rows))


def paired(pool, intents, row):
    chain = pool.chain
    side = Counter()
    crypto = ComponentCrypto(pool.library)
    trace(crypto, side)
    target = pool.cores[1-pool.slot] if pool.cores else None
    pool.chain, seal = job_round.certify(chain, intents, pool.keys, pool.journals, crypto,
                                        Journal, row, side, helper_cpu=target)
    row.update(side)
    row["helper_hits"] = crypto.verification_cache_hits
    height = seal["native_block"]["body"]["height"]
    location = pool.archive/"seals"/f"{height:08d}"
    anchor = c.proof_components.anchor(chain)
    parts = c.proof_components.prepare(dict(source="peer-sync", seal=seal), "seal", anchor)
    with measure(row, "seal_write"):
        c.proof_components.publish(location, parts)
    with measure(row, "seal_fetch"):
        recovered = c.proof_components.load(location, "seal", anchor)["seal"]
        require(recovered == seal, "stored proof changed")
    dict.update(row, height=height, tip=pool.chain.tip, seal_component_bytes=parts.wire_bytes,
                envelope_bytes=len(codec.canonical(intents)))
    return recovered["native_block"]


def lane(pool, relay, wave, width, start, barrier, permit):
    if barrier:
        barrier.wait(timeout=30)
    blocks, outcomes = [], []
    slot = pool.slot
    offer = list(tasks(slot, wave))
    for first in range(0, 2, width):
        begin = now()-start
        group = {k: SimpleNamespace(budget=budget, inputs=inputs, initial=balance(pool.chain, f"worker-{k}"))
                 for k, budget, inputs in offer[first:first+width]}
        ids = [task.budget["job"] for task in group.values()]
        for phase in job_cohort.STAGES:
            row = pool.row
            row.clear()
            dict.update(row, slot=slot, phase=phase, wave=wave, jobs=ids, begin_ns=now()-start)
            before = pool.crypto.verification_cache_hits
            with measure(row, "stage"):
                with measure(row, "work"):
                    requests = [stage(k, work, phase) for k, work in group.items()]
                # A stage waits before any envelope is signed. The inclusive timer
                # and scheduled payout retain this delay. Never start a second
                # signer group while both CPUs serve the first certificate.
                ready = now()
                with permit if width == 2 else nullcontext():
                    row["admission_ns"] = now() - ready
                    with measure(row, "envelopes"):
                        intents = [envelope(pool, actor, phase, data) for actor, data in requests]
                    with measure(row, "block"):
                        block = (base.certify if width == 1 else paired)(pool, intents, row)
                    row["ready_to_seal_ns"] = now() - ready
                for section in ("block", "stage"):
                    row[section+"_cpu_ns"] += row["helper_cpu_ns"]
                fault = (wave, slot, first, phase) == (1, 0, 0, "job_review")
                relay.observe(pool, block, row, fault)
                for k, work in group.items():
                    independent = relay.history._sources[slot]
                    record = independent._state["compute"]["jobs"][work.budget["job"]]
                    require(record == pool.chain._state["compute"]["jobs"][work.budget["job"]] and
                            record["amount"] == work.budget["amount"] and record["spec"] == work.budget["spec"],
                            "changed Job or funding")
                    require(record["escrow"] == (0 if phase == "job_settle" else 15), "wrong escrow")
                    if phase == "job_settle":
                        require(record["status"] == "settled" and record["verdict"] == work.verdict["verdict"]
                                and record["evidence"] == work.delivery["evidence"]
                                and balance(independent, f"worker-{k}") == work.initial+9, "unpaid Job")
            row["verification_hits"] = pool.crypto.verification_cache_hits-before + row["helper_hits"]
            row["producer_off_cpu_ns"] = row["block_ns"]-row["block_cpu_ns"]+row["helper_cpu_ns"]
            blocks.append(dict(row))
        end = now()-start
        outcomes.extend(dict(job=job, slot=slot, wave=wave, due_ns=wave*STEP, begin_ns=begin,
                             payout_ns=end, tip=pool.chain.tip, height=pool.chain.height) for job in ids)
    return blocks, outcomes


def execute(root, lib, mode, width, out, *, bind=(), archive=None):
    t, c0 = now(), b.cpu()
    peers, relay, registry, opening = open_pools(root, lib)
    opening.update(wall_ns=now()-t, cpu_ns=b.cpu()-c0)
    public = relay.root
    permit = Lock()
    for p in peers:
        p.cores = bind
        p.library = lib
    disk, wire, initial_io = b.sizes(root), relay.bytes, io()
    blocks, outcomes = [], []
    cpu, start = b.cpu(), now()
    with ThreadPoolExecutor(max_workers=2) as workers:
        for wave in range(base.WAVES):
            sleep(max(0, (start+STEP*wave-now())/S))
            barrier = Barrier(2) if mode == "parallel" else None

            def run(i):
                if not bind:
                    return lane(peers[i], relay, wave, width, start, barrier, permit)
                # Linux pid 0 targets the calling thread. Restore its exact mask
                # before returning to the executor, including on failed work.
                previous = os.sched_getaffinity(0)
                require(previous == set(bind), "different two-CPU allowance")
                try:
                    os.sched_setaffinity(0, {bind[i]})
                    require(os.sched_getaffinity(0) == {bind[i]}, "incorrect worker affinity")
                    rows, paid = lane(peers[i], relay, wave, width, start, barrier, permit)
                    for row in rows:
                        row["logical_cpu"] = bind[i]
                    return rows, paid
                finally:
                    os.sched_setaffinity(0, previous)

            lanes = list(workers.map(run, (0, 1))) if barrier else [run(i) for i in (0, 1)]
            overlap = min(r[-1]["payout_ns"] for _, r in lanes)-max(r[0]["begin_ns"] for _, r in lanes)
            require((overlap > 0) == bool(barrier), "incorrect concurrency")
            for rows, paid in lanes:
                blocks.extend(rows)
                outcomes.extend(paid)
            # Preserve completed evidence even on an abrupt interruption.
            save(out/f"{mode}-{width}-wave{wave}.json", b.encode(dict(lanes=lanes, overlap_ns=max(0, overlap))))
            busy.emit(mode, width, "wave", wave+1, "confirmed", len(outcomes), "elapsed_ns", now()-start)
        sleep(max(0, (start+STEP*base.WAVES-now())/S))
    totals = audit(peers, registry)
    elapsed, used = now()-start, b.cpu()-cpu
    stats = io()-initial_io
    journals = [path for p in peers for path in p.journals.glob("*.sqlite3")]
    require(len(journals) == 4*len(blocks), "missing journals")
    resources = dict(cpu_ns=used, wall_ns=elapsed, rss_kib_process_high_water=busy.rss(), proc_io=stats,
                     storage_growth_bytes=b.sizes(root)-disk, relay_bytes=relay.bytes-wire,
                     journal_count=len(journals), journal_bytes=sum(j.stat().st_size for j in journals),
                     backup_bytes=sum(b.sizes(p.standby) for p in peers))
    require(resources["relay_bytes"] == sum(r["relay"]["raw_bytes"] for r in blocks) and
            all(all(r["sign_"+suite] == 13+width and r["relay"]["check_"+suite] >= 4+width
                    for suite in ledger.PQ_ONLY_ALGORITHMS) for r in blocks), "signature or byte shortfall")
    exits = busy.retire(peers, relay)
    require(totals == audit(peers, registry), "retirement changed balances")
    busy.write(public/"order.json", relay.order)
    before, previous = now(), b.cpu()
    replay = json.loads(subprocess.check_output([sys.executable, "-IB", str(Path(__file__)), "cold", public, PROFILE, str(width)]))
    recovery, recovery_cpu = now()-before, b.cpu()-previous
    require(replay["blocks_sha256"] == bind_rows(blocks) and replay["verified_payouts"] == len(outcomes) and
            replay["checkpoints"] == [c.checkpoint(p.chain) for p in peers] and
            replay["digest"] == relay.hashes.hexdigest() and replay["totals"] == totals,
            "public replay mismatch")
    full = b.cpu()-c0
    wall = now()-t
    rating = base.score(blocks, outcomes, width, used, recovery)
    path = archive/f"{PROFILE}-{mode}-{width}.zip"
    store_history(public, relay.order, path)
    return dict(mode=mode, width=width, opening=opening, resources=resources,
                history=dict(name=path.name, sha256=b.digest(path), bytes=path.stat().st_size),
                totals=totals, exits=exits, replay=replay, recovery_ns=recovery, recovery_cpu_ns=recovery_cpu,
                score=rating, breakdown=base.breakdown(blocks),
                extra=extra(blocks, outcomes, rating, used, full),
                total_cpu_ns=full, total_wall_ns=wall)


def plan(cores, wheel):
    return dict(profile=PROFILE, order=base.ORDER, seed=base.SEED, step_ns=STEP, waves=base.WAVES,
                cpus=cores, pin=PROFILE != "short", test_per_role=base.OPENING, wheel=wheel, provider=b.PROVIDER,
                fault="slot 0 wave index 1 first review primary unavailable",
                code={p.name:b.digest(p) for p in (Path(__file__), Path(job_round.__file__), Path(base.__file__),
                      HERE/"busy_192.py", HERE/"busy_plan.py", HERE/"pool_bench.py", HERE/"useful_regression.py")},
                limits=base.LIMITS, policy=base.POLICY, shape=vars(base.SHAPE),
                offer_sha256=b.pin([list(tasks(i, w)) for w in range(base.WAVES) for i in range(2)]),
                scope="one host, local TEST, logical proof delivery, FULL journals on tmpfs, OS cache available",
                live_credit=0, promotion=False)


def main():
    os.umask(0o077)
    if len(sys.argv) == 5 and sys.argv[1] == "cold":
        configure(sys.argv[3])
        print(json.dumps(cold(Path(sys.argv[2]), int(sys.argv[4])), sort_keys=True))
        return
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--profile", required=True, choices=PROFILES)
    args = parser.parse_args()
    configure(args.profile)
    lib = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    cores = sorted(os.sched_getaffinity(0))
    require(len(cores) == 2 and b.digest(lib) == b.PROVIDER, "pin registered provider and two CPUs")
    useful_regression.check(args.wheel, args.sha256)
    args.out.mkdir(mode=0o700)
    args.archives.mkdir(mode=0o700, exist_ok=True)
    declaration = plan(cores, args.sha256)
    busy.write(args.out/"plan.json", declaration)
    arms = []
    for mode, width in base.ORDER:
        with TemporaryDirectory() as tmp:
            result = execute(Path(tmp), lib, mode, width, args.out,
                             bind=cores if declaration["pin"] else (), archive=args.archives)
        busy.write(args.out/f"{mode}-{width}.json", result)
        arms.append(result)
    useful_regression.check(args.wheel, args.sha256)
    summary = dict(comparison=assess(arms), promotion=False, live_credit=0,
                   evidence={p.name: b.digest(p) for p in sorted(args.out.glob("*.json"))})
    busy.write(args.out/"summary.json", summary)
    print(json.dumps(summary["comparison"], sort_keys=True))


if __name__ == "__main__":
    main()
