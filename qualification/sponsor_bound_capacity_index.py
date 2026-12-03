"""Compare native proof generation with SQLite retrieval of the same authenticated sponsor-bound records."""
from argparse import ArgumentParser
from contextlib import closing
from os import link
from pathlib import Path
from sqlite3 import connect, sqlite_version
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis import wallet
from cryptogenesis.codec import canonical, loads
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.sponsor_bound_capacity import MAX_TRIAL, charter, require
from qualification.unified_network import StandardCrypto
from sovereign_compute import frontier_capture as capture, native_sdk


def distribution(values):
    ordered = sorted(values)
    n = len(ordered)
    return {"n": n, "min": ordered[0], "median": ordered[(n - 1) // 2],
            "p95": ordered[(95 * n + 99) // 100 - 1], "max": ordered[-1], "sum": sum(ordered)}


def benchmark(directory, database, head, archived, source, count, backend):
    require(not database.exists() and not database.is_symlink(), "select a new proof database")
    genesis = wallet.read_json(directory / "genesis.json")
    require("financial_authority" not in genesis and type(count) is int and 33 <= count <= MAX_TRIAL, "select the bounded valueless capacity history")
    with closing(NativeHistory(genesis, head["chain_id"], seal_reader(directory / "seals"),
                               backend=backend, retain_blocks=False)) as history:
        history.advance(archived["height"], archived["block_id"])
        require(state_head(history.ledger) == archived, "wrong independently selected archive checkpoint")
        history.advance(head["height"], head["block_id"], checkpoint=archived)
        chain = history.ledger
        require(state_head(chain) == head, "wrong independently selected terminal checkpoint")
        terms = charter(chain.chain_id, source, count)
        agreements = terms["agreements"][:count]
        rows = chain._state["compute"]["jobs"]
        keys = sorted(capture.job_id(a) for a in agreements)
        require(set(keys) == set(rows) and all(capture._job(chain, a)["status"] in ("settled", "refunded")
                                               for a in agreements), "terminal recorded sponsor cohort differs")
        with TemporaryDirectory(dir=database.parent) as folder:
            work = Path(folder) / "proofs.sqlite"
            sizes = []
            begin = perf_counter_ns()
            with closing(connect(work)) as writer, writer:
                writer.execute("CREATE TABLE proof (job TEXT PRIMARY KEY, bundle BLOB NOT NULL) WITHOUT ROWID")
                for key in keys:
                    proof = native_sdk.record_proof(chain, "jobs", key)
                    require(native_sdk.verify_record_proof(proof, head["state_root"], "jobs", key) == rows[key],
                            "native construction produced a different funded record")
                    blob = canonical(proof)
                    writer.execute("INSERT INTO proof VALUES (?, ?)", (key, blob))
                    sizes.append(len(blob))
            build_ns = perf_counter_ns() - begin
            fresh_ns, sqlite_ns = [], []
            with closing(connect(work.resolve().as_uri() + "?mode=ro", uri=True)) as reader:
                require(reader.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity check failed")
                for position, key in enumerate(keys):
                    # Alternate the two arms; OS caches are warm after the index build.
                    arms = ("sqlite", "native") if position % 2 else ("native", "sqlite")
                    for arm in arms:
                        before = perf_counter_ns()
                        if arm == "sqlite":
                            blob, = reader.execute("SELECT bundle FROM proof WHERE job=?", (key,)).fetchone()
                            proof = loads(blob)
                        else:
                            proof = native_sdk.record_proof(chain, "jobs", key)
                        result = native_sdk.verify_record_proof(proof, head["state_root"], "jobs", key)
                        elapsed = perf_counter_ns() - before
                        require(result == rows[key], "lookup differs from consensus-certified record")
                        (sqlite_ns if arm == "sqlite" else fresh_ns).append(elapsed)
                bad, = reader.execute("SELECT bundle FROM proof WHERE job=?", (keys[0],)).fetchone()
                for root, key in ((archived["state_root"], keys[0]), (head["state_root"], keys[1])):
                    try:
                        native_sdk.verify_record_proof(loads(bad), root, "jobs", key)
                    except ValueError:
                        pass
                    else:
                        raise ValueError("public cached proof accepted a substituted checkpoint or identity")
            link(work, database)
    return {"schema": "sovereign.sponsor-bound-job-proof-index.v1", "source": source, "head": head, "archived": archived,
            "rows": count, "sqlite_version": sqlite_version, "sqlite_bytes": database.stat().st_size,
            "build_and_verify_ns": build_ns, "canonical_proof_bytes": distribution(sizes),
            "fresh_native_generate_and_verify_ns": distribution(fresh_ns),
            "sqlite_read_decode_and_verify_ns": distribution(sqlite_ns), "refused": ["wrong-root", "wrong-job"],
            "scope": "One local warm query per native Job per arm. Both arms verify the same native membership proof."}


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("directory", type=Path)
    ap.add_argument("database", type=Path)
    ap.add_argument("--head", type=Path, required=True)
    ap.add_argument("--archive-head", type=Path, required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--jobs", type=int, default=257)
    ap.add_argument("--libcrypto", type=Path, required=True)
    args = ap.parse_args()
    print(canonical(benchmark(args.directory, args.database, wallet.read_json(args.head),
        wallet.read_json(args.archive_head), args.source, args.jobs, StandardCrypto(memory_library=str(args.libcrypto)))).decode())


if __name__ == "__main__":
    main()
