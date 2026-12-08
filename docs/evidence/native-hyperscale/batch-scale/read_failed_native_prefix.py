"""Verify the public prefixes retained when the longer TEST control stopped."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import json
import sys

from cryptogenesis.ledger import block_id
from cryptogenesis.wallet import read_json, write_json
from qualification.consensus_scale_ramp import checkpoint, source_identity
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_rules import StandardNativeLedger
from qualification.validation_transcendence import require
from sovereign_compute.native import locked_supply


def verify(folder):
    genesis = read_json(folder / "genesis.json")
    initial = StandardNativeLedger(genesis)
    paths = sorted((folder / "seals").glob("*.json"))
    require([int(path.stem) for path in paths] == list(range(1, len(paths) + 1)), "native prefix contains a gap")
    last = block_id(read_json(paths[-1])["native_block"]["body"]) if paths else initial.tip
    with closing(NativeHistory(genesis, initial.chain_id, seal_reader(folder / "seals"))) as history:
        chain, blocks = history.advance(len(paths), last)
        state = chain.state
        accounted = sum(row["balance"] for row in state["accounts"].values())
        held = locked_supply(state)
        require(accounted + held == sum(row["balance"] for row in genesis["accounts"].values()),
                "retained TEST prefix has a conservation mismatch")
        return {"domain": folder.name, "checkpoint": checkpoint(chain), "verified_blocks": len(blocks),
                "accounted_spendable_TEST": accounted, "escrow_TEST": held,
                "settled_jobs_before_stop": sum(row["status"] == "settled"
                                                for row in state.get("compute", {}).get("jobs", {}).values())}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(verify, sorted((root / "evidence/single").glob("domain-*"))))
    require(len(outcomes) == 25, "the interrupted cohort lacks a domain genesis")
    source, tree = source_identity()
    status = {"source": source, "tree": tree, "verified_prefix_blocks": sum(row["verified_blocks"] for row in outcomes),
              "settled_jobs_observed_in_prefixes": sum(row["settled_jobs_before_stop"] for row in outcomes),
              "held_escrow_across_incomplete_TEST_prefixes": sum(row["escrow_TEST"] for row in outcomes),
              "outcomes": outcomes}
    write_json(root / "verified-failure-prefixes.json", status)
    print(json.dumps({k: v for k, v in status.items() if k != "outcomes"}, sort_keys=True))
