"""Measure disk-backed state proofs and compare ordinary indexed SQLite lookup."""

from argparse import ArgumentParser
from collections import defaultdict
from contextlib import closing
from math import ceil
from pathlib import Path
from statistics import median
import json
import platform
import random
import sqlite3
import sys
import time

from cryptogenesis.codec import canonical
from cryptogenesis.partitioned_state import MAX_ROWS, PartitionedState, verify


def peak_rss_bytes():
    try:
        import resource
    except ImportError:
        return None
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if sys.platform == "darwin" else value * 1024


def distribution(values):
    ordered = sorted(values)
    return {"median": median(values), "p95": ordered[ceil(len(ordered) * 0.95) - 1],
            "p99": ordered[ceil(len(ordered) * 0.99) - 1]}


def _duration(start):
    return round(time.perf_counter() - start, 6)


def _size(folder):
    return sum(file.stat().st_size for file in folder.glob("*.sqlite3"))


def benchmark(folder, account_count, contract_count, bits):
    if not 1 <= account_count or not 1 <= contract_count or not 0 <= bits <= 3:
        raise ValueError("choose positive counts and at most eight shards per benchmark batch")
    folder.mkdir(parents=True, exist_ok=False)
    projected = PartitionedState(folder / "partitioned", bits=bits)
    root = projected.root()
    plain = folder / "plain.sqlite3"
    with closing(sqlite3.connect(plain)) as sql:
        sql.execute("CREATE TABLE records(section TEXT, identity TEXT, value BLOB, PRIMARY KEY(section, identity)) WITHOUT ROWID")
        sections = {"accounts": account_count, "contracts": contract_count}
        times = defaultdict(float)
        for section, total in sections.items():
            for start in range(0, total, MAX_ROWS):
                rows = [(section, str(i), {"balance": 0, "nonce": i, "owner": f"subject-{i}"})
                        for i in range(start, min(start + MAX_ROWS, total))]
                begin = time.perf_counter()
                cpu = time.process_time()
                root = projected.append(rows, root)
                times["partitioned_write_cpu_seconds"] += time.process_time() - cpu
                times["partitioned_write_seconds"] += _duration(begin)
                begin = time.perf_counter()
                cpu = time.process_time()
                with sql:
                    sql.executemany("INSERT INTO records VALUES(?,?,?)",
                                    ((s, k, canonical(v)) for s, k, v in rows))
                times["plain_write_seconds"] += _duration(begin)
                times["plain_write_cpu_seconds"] += time.process_time() - cpu
        reader = PartitionedState(projected.directory)
        rng = random.Random(1781)
        queries = [(s, str(rng.randrange(n))) for s, n in sections.items() for _ in range(80)]
        queries += [(s, "known-absent") for s in sections]
        sizes, portable, t_sql, t_proofs, t_verify = [], [], [], [], []
        for section, identity in queries:
            start = time.perf_counter()
            item = sql.execute("SELECT value FROM records WHERE section=? AND identity=?", (section, identity)).fetchone()
            t_sql.append(_duration(start))
            start = time.perf_counter()
            packet = reader.proof(section, identity, root)
            t_proofs.append(_duration(start))
            sizes.append(len(canonical(packet)))
            portable.append(len(packet["path"]))
            start = time.perf_counter()
            value = verify(packet, root, section, identity)
            t_verify.append(_duration(start))
            if (canonical(value) if value is not None else None) != (item[0] if item else None):
                raise ValueError("authenticated query and SQLite disagree")
        return {"schema": "sov.partitioned-state-benchmark.v1", "profile": "synthetic records; no native admissions",
                "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                "filesystem": "operator-selected", "machine": platform.machine(),
                "peak_process_rss_bytes_both_paths": peak_rss_bytes(),
                "indexed_rows_per_second": round((account_count + contract_count) / times["partitioned_write_seconds"], 3),
                "finalized_native_operations": 0, "network_bytes": 0, "counts": sections, "physical_shards": 1 << bits,
                "max_batch_rows": MAX_ROWS, "query_count": len(queries), "root": root,
                "partitioned_bytes": _size(projected.directory), "plain_bytes": plain.stat().st_size,
                "proof_bytes": distribution(sizes), "nonempty_siblings": distribution(portable), "sqlite_lookup_seconds": distribution(t_sql),
                "proof_lookup_seconds": distribution(t_proofs), "proof_verify_seconds": distribution(t_verify),
                **{name: round(value, 6) for name, value in times.items()}}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--accounts", type=int, required=True)
    parser.add_argument("--contracts", type=int, required=True)
    parser.add_argument("--bits", type=int, default=3)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.destination, args.accounts, args.contracts, args.bits), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
