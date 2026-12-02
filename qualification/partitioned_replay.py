"""Replay a pinned native history and reconstruct identical observer roots on two layouts."""

from argparse import ArgumentParser
from pathlib import Path
import json
import time

from cryptogenesis import sdk, state_pages, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.partitioned_import import import_slice
from cryptogenesis.partitioned_state import PartitionedState, verify
from qualification.checkpoint_sync import page_name, publish, state_head
from qualification.native_history import NativeHistory, seal_reader


def qualify(history_dir, pin, directory):
    directory.mkdir(parents=True, exist_ok=False)
    genesis = wallet.read_json(history_dir / "genesis.json")
    start = time.perf_counter()
    history = NativeHistory(genesis, pin["chain_id"], seal_reader(history_dir / "seals"), retain_blocks=False)
    ledger, _ = history.advance(pin["height"], pin["block_id"])
    if state_head(ledger) != pin:
        raise ValueError("native replay differs from independently retained head")
    source_seconds = time.perf_counter() - start
    snapshot = directory / "snapshot"
    package = publish(ledger, snapshot)
    fetch = lambda commitment: wallet.read_json(snapshot / "pages" / page_name(commitment))
    layouts = []
    for bits in (0, 4):
        start = time.perf_counter()
        folder = directory / f"layout-{bits}"
        store = PartitionedState(folder, bits=bits)
        result = import_slice(store, package, genesis, pin, fetch, max_records=1)
        calls = 1
        while not result["cursor"]["complete"]:
            # Opening a fresh connection and resuming also exercises restart at the first row.
            result = import_slice(PartitionedState(folder), package, genesis, pin, fetch, max_records=17)
            calls += 1
        root = result["root"]
        checked, absent = 0, 0
        maximum = 0
        for section, size, count in state_pages.layout(package["index"]):
            if section == "accounts":
                records = ledger.state["accounts"]
            elif section == "commissions":
                records = ledger.state["omega_reserve"]["commissions"]
            else:
                records = ledger.state["compute"][section]
            for identity, expected in records.items():
                proof = store.proof(section, identity, root)
                if verify(proof, root, section, identity) != expected:
                    raise ValueError("actual native record did not survive repartitioning")
                checked += 1
                maximum = max(maximum, len(canonical(proof)))
            missing = "qualification-absent"
            if missing in records or verify(store.proof(section, missing, root), root, section, missing) is not None:
                raise ValueError("missing native record has no valid absence proof")
            absent += 1
        layouts.append({"bits": bits, "root": root, "resumed_calls": calls, "all_records_checked": checked,
                        "absent_records_checked": absent, "max_proof_bytes": maximum,
                        "seconds_including_proofs": round(time.perf_counter() - start, 6)})
    if layouts[0]["root"] != layouts[1]["root"]:
        raise ValueError("physical partition count changed logical state")
    conserved = sdk.native_supply(ledger)
    if sum(result["cursor"]["buckets"].values()) != int(conserved["total"]):
        raise ValueError("projection disagrees with native custody audit")
    return {"schema": "sov.certified-partitioned-projection.v1", "head": pin,
            "replay_seconds": round(source_seconds, 6), "native_supply": conserved, "layouts": layouts,
            "sections": result["cursor"]["counts"], "buckets": result["cursor"]["buckets"]}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(qualify(args.history, wallet.read_json(args.pins), args.destination),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
