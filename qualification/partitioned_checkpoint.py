"""Measure interrupted disk projection of a pinned valueless native radix checkpoint."""

from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter_ns
import json

from cryptogenesis import sdk, state_proof, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.partitioned_import import import_slice
from cryptogenesis.partitioned_state import MAX_ROWS, PartitionedState, verify
from qualification.checkpoint_sync import page_name


def qualify(history, pin, destination, *, bits=3, max_records=MAX_ROWS):
    genesis = wallet.read_json(history / "genesis.json")
    package = wallet.read_json(history / "snapshot/manifest.json")
    if "account_tree" not in package["index"]:
        raise ValueError("select a checkpoint with governed native account state")
    sample = wallet.read_json(history / "balance-proof.json")
    account = sample["account"]
    balance = sdk.verify_balance_proof(sample, chain_id=pin["chain_id"], height=pin["height"],
                                       tip=pin["block_id"], state_root=pin["state_root"], account=account)
    expected = state_proof.verify_record_proof(sample["record"], pin["state_root"], "accounts",
                                              account, sdk.ACCOUNT_RECORD)
    destination.mkdir(parents=True, exist_ok=False)
    reads = transferred = 0

    def fetch(commitment):
        nonlocal reads, transferred
        path = history / "snapshot/pages" / page_name(commitment)
        reads += 1
        transferred += path.stat().st_size
        return wallet.read_json(path)

    slices = measured_ns = worst_ns = max_fetches = 0
    start = perf_counter_ns()
    store = PartitionedState(destination, bits=bits)
    while True:
        before, previous = perf_counter_ns(), reads
        # Close the first slice inside a bucket and resume from a newly opened store.
        result = import_slice(store, package, genesis, pin, fetch, max_records=max_records if slices else 1)
        duration = perf_counter_ns() - before
        slices += 1
        measured_ns += duration
        worst_ns = max(worst_ns, duration)
        max_fetches = max(max_fetches, reads - previous)
        if result["cursor"]["complete"]:
            break
        store = PartitionedState(destination)
    total = perf_counter_ns() - start
    root = result["root"]
    started = perf_counter_ns()
    proof = store.proof("accounts", account, root)
    if verify(proof, root, "accounts", account) != expected:
        raise ValueError("partitioned account differs from the certified native wallet record")
    proof_time = perf_counter_ns() - started
    return {"schema": "sov.native-account-partitioned-recovery.v1", "head": pin,
            "profile": "valueless, single-host checkpoint projection", "bits": bits, "max_records": max_records,
            "slices": slices, "import_ns": total, "worst_slice_ns": worst_ns,
            "mean_slice_ns": measured_ns // slices, "max_object_reads_per_slice": max_fetches,
            "object_reads": reads, "object_bytes_read": transferred,
            "database_bytes": sum(f.stat().st_size for f in destination.iterdir() if f.is_file()),
            "root": root, "sections": result["cursor"]["counts"], "custody": result["cursor"]["buckets"],
            "wallet_balance": balance, "wallet_proof_bytes": len(canonical(proof)),
            "wallet_proof_create_and_verify_ns": proof_time}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--bits", type=int, default=3)
    parser.add_argument("--max-records", type=int, default=MAX_ROWS)
    args = parser.parse_args()
    print(json.dumps(qualify(args.history, wallet.read_json(args.pins), args.destination,
                             bits=args.bits, max_records=args.max_records), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
