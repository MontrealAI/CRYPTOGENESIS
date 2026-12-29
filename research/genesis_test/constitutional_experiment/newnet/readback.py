"""Rebuild the bounded TEST history on a new reader without keys, receipts or live access."""
import argparse
import json
from pathlib import Path
from cryptogenesis import evolution_registry
from cryptogenesis.ledger import Ledger
from cryptogenesis.codec import canonical
from sovereign_compute import native, native_sdk
from . import profile, node, program
from .custody import require


def verify(directory, genesis_sha256, checkpoint_sha256):
    genesis = directory / "genesis.json"
    last = directory / f"witness-{node.END}"
    require(profile.sha(genesis.read_bytes()) == genesis_sha256 and
            profile.sha(last.read_bytes()) == checkpoint_sha256, "detached trust pins differ")
    g = node.read(genesis)
    require(profile.selected(g), "a different profile cannot be used here")
    ledger = Ledger(g)
    events = []
    for height in range(1, node.END + 1):
        block = node.read(directory / f"block-{height}")
        receipt = ledger.commit(block)
        node.verify_checkpoint(ledger, node.read(directory / f"witness-{height}"))
        require(ledger.height == height and ledger.state_commitment() == receipt["state_root"],
                "certified state mismatch")
        tx, = block["body"]["transactions"]
        kind = tx["body"]["kind"]
        txid = profile.sha(canonical(tx))
        record = {"height": height, "block": ledger.tip, "state": receipt["state_root"],
                  "kind": kind, "envelope_sha256": txid}
        if kind == "compute":
            proof = native_sdk.record_proof(ledger, "receipts", txid)
            result = native_sdk.verify_record_proof(proof, record["state"], "receipts", txid)
            require(result["height"] == height and result["status"] == "committed",
                    "execution receipt mismatch")
            record["execution"] = result
        if kind == "transfer":
            record.update(sender=tx["body"]["actor"], **tx["body"]["payload"])
        events.append(record)
    require([e["kind"] for e in events] == [profile.KIND, "transfer", "transfer"] + ["compute"] * 9,
            "unexpected certified sequence")
    state = ledger.state
    require(state["governors"] == {} and state["founding"]["mode"] == "founding"
            and state["founding"]["last"]["governor_votes"] == 0, "unexpected authority")
    require(events[2]["sender"] == "builder" and events[2]["to"] == "visitor" and
            events[2]["amount"] == state["accounts"]["visitor"]["balance"] == 10000,
            "payment does not match the receipt")
    require(program._supply(ledger) == 10**18, "TEST supply mismatch")
    evolution_registry.validate_snapshot(g, state, ledger.height)
    native.validate_snapshot(ledger, state, ledger.height)
    evm = events[4]["execution"]["evm"]
    require(evm["output"] == f"{888:064x}" and evm["outcome"] == "success", "EVM mismatch")
    balances = program._balances(ledger, 1, "builder", "visitor")
    return {"head": node.checkpoint(ledger), "network": g["name"], "receipts": events,
            "genesis_sha256": genesis_sha256, "checkpoint_sha256": checkpoint_sha256,
            "supply_atoms": str(program._supply(ledger)), "asset_balances": balances,
            "scope": node.BOUNDARY, "live_opening": "HOLD"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("genesis_sha256")
    parser.add_argument("checkpoint_sha256")
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2))
