"""Reproducible deterministic commission archive storage and proof cost experiment."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from math import ceil
import platform
import sqlite3
import statistics
from time import perf_counter, process_time

from cryptogenesis import commission_archive as archive, commission_index as durable
from cryptogenesis.codec import canonical


def identity(label):
    return sha256(label.encode("ascii")).hexdigest()


def record_pair(number):
    job = f"study-{number}"
    opened = {"body": {"kind": "commission_contribution", "payload": {"job": job, "work_id": identity(job),
              "amount": 1, "criteria": identity("criteria"), "payee": "worker", "beneficiary": "recipient"}},
              "approvals": {"commissioner": {}}}
    paid = {"body": {"kind": "reward_contribution", "payload": {"job": job, "artifact": identity("a" + job),
            "evidence": identity("e" + job)}}, "proof": {"reviewers": {"reviewer": {}}}}
    return opened, paid


def percentiles(samples):
    ordered = sorted(samples)
    return {"p50": statistics.median(ordered), "p95": ordered[ceil(len(ordered) * .95) - 1],
            "p99": ordered[ceil(len(ordered) * .99) - 1]}


def conventional(path, previous, count, requests):
    start, cpu = perf_counter(), process_time()
    db = sqlite3.connect(path)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS records(kind TEXT, identity TEXT, value BLOB NOT NULL, "
                   "PRIMARY KEY(kind,identity)) WITHOUT ROWID")
        for begin in range(previous, count, 16):
            with db:
                for number in range(begin, min(count, begin + 16)):
                    opened, paid = record_pair(number)
                    order = archive.opening(opened["body"]["payload"])
                    job = order.pop("job")
                    order.update(commission_height=number * 2 + 1, commissioners=sorted(opened["approvals"]))
                    closed = archive.closed_record(order, paid["body"]["payload"], paid["proof"]["reviewers"], number * 2 + 2)
                    rows = archive.opening_records(opened["body"]["payload"]) + archive.closed_records(job, closed)
                    db.executemany("INSERT INTO records VALUES(?,?,?)",
                                   [(kind, identity, canonical(value)) for kind, identity, value in rows])
        wall_seconds, cpu_seconds = perf_counter() - start, process_time() - cpu
        latencies = []
        for job, expected in requests:
            start = perf_counter()
            row = db.execute("SELECT value FROM records WHERE kind='receipt' AND identity=?", (job,)).fetchone()
            latencies.append(perf_counter() - start)
            if (None if row is None else row[0]) != expected:
                raise ValueError("ordinary SQL and authenticated lookup returned different records")
    finally:
        db.close()
    return {"insert_wall_seconds": wall_seconds, "insert_cpu_seconds": cpu_seconds,
            "sqlite_bytes": path.stat().st_size, "query_seconds": percentiles(latencies)}


def run(path, sizes=(128, 1024, 4097)):
    baseline = path.with_name(path.name + ".baseline")
    if any(p.exists() or p.is_symlink() for p in (path, baseline)):
        raise FileExistsError(path)
    output = []
    previous = 0
    for count in sizes:
        wall, cpu = perf_counter(), process_time()
        with durable.open_index(path) as index:
            for begin in range(previous, count, 16):
                index.db.execute("BEGIN IMMEDIATE")
                try:
                    for i in range(begin, min(begin + 16, count)):
                        opened, paid = record_pair(i)
                        index.record(opened, i * 2 + 1)
                        index.record(paid, i * 2 + 2)
                    index.db.commit()
                except BaseException:
                    index.db.rollback()
                    raise
            root = index.root
            rows, = index.db.execute("SELECT count(*) FROM sparse_nodes").fetchone()
        insert_seconds, insert_cpu = perf_counter() - wall, process_time() - cpu
        trials, verify_times, proof_bytes, requests = [], [], [], []
        with durable.open_index(path) as index:
            for i in range(64):
                job = "unregistered-" + str(i) if i % 2 else "study-" + str((i * 7919) % count)
                start = perf_counter()
                packet = index.prove("receipt", job, root)
                trials.append(perf_counter() - start)
                start = perf_counter()
                value = durable.verify(packet, "receipt", job, root)
                verify_times.append(perf_counter() - start)
                if (value is None) != bool(i % 2):
                    raise ValueError("archive presence differs from the generated workload")
                if value is not None:
                    archive.verify_receipt(job, value, packet["path"], root)
                proof_bytes.append(len(canonical(packet)))
                requests.append((job, canonical(value) if value is not None else None))
            with index.staged():
                try:
                    opened, _ = record_pair(0)
                    index.record(opened, count * 2 + 1)
                except ValueError:
                    duplicate = True
                else:
                    raise ValueError("duplicate archive identity accepted")
        output.append({"commissions": count, "leaves": 5 * count, "sparse_rows": rows, "archive_root": root,
                       "sqlite_bytes": path.stat().st_size, "additional_commissions": count - previous,
                       "insert_wall_seconds": insert_seconds, "insert_cpu_seconds": insert_cpu,
                       "membership_absence_queries": len(trials), "proof_bytes_max": max(proof_bytes),
                       "query_seconds_median": statistics.median(trials), "verify_seconds_median": statistics.median(verify_times),
                       "query_seconds": percentiles(trials), "verify_seconds": percentiles(verify_times),
                       "commissions_per_second": (count - previous) / insert_seconds,
                       "ordinary_sql": conventional(baseline, previous, count, requests),
                       "duplicate_refused": duplicate})
        previous = count
    return {"profile": "unsigned observer projection", "signed_payments": 0, "revenue": 0,
            "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
            "machine": platform.machine(), "network_bytes": 0, "rows": output}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_database", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.new_database), sort_keys=True, indent=2))
