"""Measure completed exact validations and durable receipt commits on CPU."""

from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
import platform
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from .engine import evaluate, render
from .queue import MAX_BATCH, enqueue, open_queue, run_batch


def workload(index):
    value = 10**21 + index
    shape = index % 8
    claim = {"kind": "escrow-reconciliation", "funded": str(value), "phase": "closed"}
    effects = [{"id": "primary", "kind": "payment", "amount": str(value)}]
    outstanding = 0
    if shape in (1, 4):
        claim["phase"] = "open" if shape == 1 else "closed"
        effects[0]["amount"] = str(value - 1)
        outstanding = 1
    elif shape == 2:
        effects[0]["amount"] = str(value - 1)
    elif shape == 3:
        effects[0]["amount"] = str(value - 1)
        effects.append({"id": "primary", "kind": "refund", "amount": "1"})
    elif shape == 6:
        claim = {"kind": "unavailable-laboratory-analysis"}
    elif shape == 7:
        effects[0]["amount"] = str(value - 1)
        effects.append({"id": "unused", "kind": "refund", "amount": "1"})
    mission = {"version": 1, "id": f"work-{index}", "purpose": "Reconcile a generated escrow evidence fixture.",
               "claim": claim}
    evidence = None if shape == 5 else {"effects": effects, "outstanding": str(outstanding)}
    return mission, evidence


def reference(mission, evidence):
    """Conventional direct exact predicate, without receipt or database costs."""
    claim = mission["claim"]
    if claim["kind"] != "escrow-reconciliation" or evidence is None:
        return "ABSTAIN"
    booked = evidence["effects"]
    outstanding = int(evidence["outstanding"])
    conserved = sum(int(row["amount"]) for row in booked) + outstanding == int(claim["funded"])
    unique = len({row["id"] for row in booked}) == len(booked)
    correct_phase = (claim["phase"] == "closed") == (outstanding == 0)
    return "PASS" if conserved and unique and correct_phase else "FAIL"


def distribution(samples):
    samples.sort()
    return {f"p{p}_ns": samples[(len(samples) * p - 1) // 100] for p in (50, 95, 99)}


def trial(size, procedure):
    counts = Counter()
    samples = []
    stride = max(1, size // 4096)
    cpu_start, start = process_time_ns(), perf_counter_ns()
    for index in range(size):
        job = workload(index)
        if index % stride == 0:
            t = perf_counter_ns()
            outcome = procedure(*job)
            samples.append(perf_counter_ns() - t)
        else:
            outcome = procedure(*job)
        counts[outcome] += 1
        # Freeze a reference outcome per shape independently of either procedure.
        if outcome != ("PASS", "PASS", "FAIL", "FAIL", "FAIL", "ABSTAIN", "ABSTAIN", "PASS")[index % 8]:
            raise ValueError(f"unexpected outcome at observation {index}")
    end, cpu_end = perf_counter_ns(), process_time_ns()
    return {"missions": size, "verdicts": dict(counts), "elapsed_ns": end - start, "cpu_ns": cpu_end - cpu_start,
            "decisions_per_second": size * 10**9 // (end - start), "latency_sample_size": len(samples),
            "decision_latency": distribution(samples)}


def durable_trial(size, directory):
    with TemporaryDirectory(dir=directory) as root:
        database = Path(root) / "worker.sqlite3"
        inserted = completed = 0
        batches = []
        cpu_start, start = process_time_ns(), perf_counter_ns()
        with closing(open_queue(database)) as db:
            for begin in range(0, size, MAX_BATCH):
                jobs = [workload(index * 8) for index in range(begin, min(begin + MAX_BATCH, size))]
                tick = perf_counter_ns()
                inserted += enqueue(db, jobs)
                completed += run_batch(db)
                batches.append(perf_counter_ns() - tick)
        end, cpu_end = perf_counter_ns(), process_time_ns()
        with closing(open_queue(database)) as db:
            persisted = db.execute("SELECT count(outcome) FROM missions").fetchone()[0]
            if inserted != size or completed != size or persisted != size or run_batch(db) != 0:
                raise ValueError("durable worker did not retain the exact number of final receipts")
        return {"admitted": inserted, "committed_and_reopened": persisted, "database_bytes": database.stat().st_size,
                "elapsed_ns": end - start, "cpu_ns": cpu_end - cpu_start,
                "receipts_per_second": size * 10**9 // (end - start), "batch_latency": distribution(batches)}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=[1000, 10000, 100000])
    parser.add_argument("--durable", type=int, default=1000)
    args = parser.parse_args(argv)
    if any(not 1 <= n <= 1_000_000 for n in args.sizes) or not 1 <= args.durable <= 10000:
        parser.error("sizes must fit the bounded CPU campaign")
    rows = []
    for size in args.sizes:
        conventional = trial(size, reference)
        typed = trial(size, lambda *job: evaluate(*job)["status"])
        if typed["verdicts"] != conventional["verdicts"]:
            raise ValueError("candidate and conventional verdict counts differ")
        rows.append({"conventional_decision_only": conventional, "typed_evidence_receipt": typed})
    print(render({"runtime": sys.version.split()[0], "machine": platform.machine(), "scope": "generated exact accounting",
                  "matched_outcomes": rows, "local_durable_receipts": durable_trial(args.durable, None)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
