"""Paired local work on two rotating TEST histories. One process, two logical CPUs.

The same two pools alternate serial and overlapping work in a fixed ABBA/BAAB
sequence. Each lane executes a local payment and a full five-stage funded Job.
The shared relay still verifies every block, with a single writer. Count neither
intermediate actions nor post-window closures as extra completed outcomes.
This small exercise diagnoses concurrency. It cannot establish sustained
capacity, independent administration or an admission decision.
"""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Lock
from time import monotonic_ns as now

from cryptogenesis import ledger, native_federation as fed, wallet
from qualification import committee_rotation_campaign as c, federation_schedule as schedule
from qualification.validation_transcendence import require
from sovereign_compute import native

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import busy_192 as busy
from busy_plan import b
import useful_pool_192 as jobs
import useful_regression


class Relay(busy.Index):
    """One causal order even when both certified local streams are ready."""
    def __init__(self, *args):
        super().__init__(*args)
        self.lock = Lock()

    def update(self, slot, height):
        with self.lock:
            super().update(slot, height)


def run(root, lib):
    start, cpu = now(), b.cpu()
    public = root/"history"
    public.mkdir(mode=0o700)
    spec = b.Screen(2, 9)
    peers = [busy.Pool(root, lib, spec, i, public) for i in range(2)]
    for p in peers:
        for name in ("inspector", "arbiter"):
            p.keys[name] = wallet.new_keys(p.crypto, ledger.PQ_ONLY_ALGORITHMS)
            p.raw["accounts"][name] = dict(policy=ledger.make_policy(p.keys[name].values()), balance=30)
            p.raw["accounts"]["alice"]["balance"] -= 30
        p.raw["native_compute"] = dict(profile=native.PROFILE, base_fee=3, fuel_price=1)
    require(schedule.unique_members(schedule.membership(p.roles, p.policies, p.records, p.evidence)
                                    for p in peers) == 18, "duplicate identities")
    registry, geneses = fed.partition([p.raw for p in peers], rotating=True)
    busy.write(public/"geneses.json", geneses)
    duties = busy.prepare(peers, spec, geneses, "useful-local-concurrency-1")
    relay = Relay(public, geneses, peers)
    held, opening = busy.connect(peers, relay, registry)
    results, counts = [], [Counter(), Counter()]
    with ThreadPoolExecutor(max_workers=2) as workers:
        for step, mode in enumerate("ABBA" "BAAB"):
            barrier = Barrier(2) if mode == "B" else None
            before, begin, wire = b.cpu(), now(), relay.bytes

            def lane(i):
                if barrier is not None:
                    barrier.wait(timeout=15)
                p = peers[i]
                first = now()-begin
                payment, = b.serve(peers, relay, "local", i)
                paid = now()-begin
                job = jobs.verify_checkpoint(p, relay, f"verify-{i}-{step}")
                return dict(slot=i, start_ns=first, paid_ns=paid, end_ns=now()-begin,
                            payment_finality_ns=payment, job_finality_ns=job,
                            checkpoint=c.checkpoint(p.chain))

            if barrier is not None:
                rows = list(workers.map(lane, (0, 1)))
            else:
                rows = [lane(i) for i in (0, 1)]
            for i, row in enumerate(rows):
                require(row["checkpoint"] == c.checkpoint(relay.history._sources[i]), "relay disagrees")
                counts[i].update(job=1, local=1)
            jobs.check(peers, registry, counts)
            elapsed, used = now()-begin, b.cpu()-before
            overlap = max(0, min(r["end_ns"] for r in rows)-max(r["start_ns"] for r in rows))
            require((overlap > 0) == (mode == "B"), "missing measured overlap")
            results.append(dict(mode="parallel" if barrier else "serial", lanes=rows, overlap_ns=overlap,
                                elapsed_ns=elapsed, cpu_ns=used, relay_bytes=relay.bytes-wire))
            busy.emit("paired batch", step, mode, elapsed, used)
    exits = busy.retire(peers, relay)
    terminal = jobs.check(peers, registry, counts)
    busy.write(public/"order.json", relay.order)
    t = now()
    recovered = json.loads(subprocess.check_output([sys.executable, "-IB", HERE/"busy_192.py", "cold", public]))
    recovery = now()-t
    require(recovered["checkpoints"] == [c.checkpoint(p.chain) for p in peers] and
            recovered["digest"] == relay.hashes.hexdigest() and recovered["totals"] == terminal and
            len(relay.order) == 232 and relay.bytes == sum(p.proof_bytes for p in peers), "replay mismatch")
    summary = {}
    for mode in ("serial", "parallel"):
        group = [r for r in results if r["mode"] == mode]
        summary[mode] = dict(median_batch_ns=median(r["elapsed_ns"] for r in group),
                             outcomes_s=16e9/sum(r["elapsed_ns"] for r in group),
                             cpu_ns_per_outcome=sum(r["cpu_ns"] for r in group)/16,
                             worst_batch_ns=max(r["elapsed_ns"] for r in group))
    return dict(scope="Two 9-member TEST fixtures, one administrator", fixed_order="ABBA-BAAB",
                cpus=sorted(os.sched_getaffinity(0)), live_credit=0, operators=0, promotion=False,
                duties=duties, isolated=held, opening=opening, results=results, exits=exits, terminal=terminal,
                replay=recovered, recovery_ns=recovery, summary=summary, relay_bytes=relay.bytes,
                public_bytes=busy.footprint(public), cpu_ns=b.cpu()-cpu, elapsed_ns=now()-start)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    lib = Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])
    require(len(os.sched_getaffinity(0)) == 2 and b.digest(lib) == b.PROVIDER, "use two CPUs and pinned provider")
    useful_regression.check(args.wheel, args.sha256)
    with TemporaryDirectory() as folder:
        result = run(Path(folder), lib)
    result.update(wheel=args.sha256, provider=b.PROVIDER, runner=b.digest(__file__))
    busy.write(args.out, result)
    print(json.dumps(result["summary"], sort_keys=True))
