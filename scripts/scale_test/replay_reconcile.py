"""Reconcile public valueless TEST history. This script never opens a signer."""
import argparse
import json
import os
from pathlib import Path

from cryptogenesis import codec, native_committee_handoff as committee, roster_funding, wallet
from qualification import committee_evidence, proof_components, validator_certificate_duties as duties
from qualification.consensus_scale_ramp import checkpoint
from qualification.committee_test_transport import CommitteeTestTransport
from qualification.component_directory import PagedEndpoints
from qualification.component_topology import read_component_topology
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("archive", type=Path)
parser.add_argument("checkpoint", type=Path)
parser.add_argument("--topology", type=Path)
parser.add_argument("--topology-sha256")
args = parser.parse_args()
genesis, read = duties.read_archive(args.archive, "component")
if genesis["native_asset"]["symbol"] != "TEST" or "financial_authority" in genesis:
    raise ValueError("this readback expects an isolated TEST chain")
expected = duties.checkpoint(wallet.read_json(args.checkpoint))
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from exact_io import reader
with reader():
    report = committee_evidence.read(args.archive / "report.json", checkpoint=wallet.read_json(args.checkpoint))
parent = StandardNativeLedger(genesis, StandardCrypto())
transport = None
if args.topology is not None:
    if not parent.committee_test or args.topology_sha256 is None:
        raise ValueError("transport readback expects an exact pinned TEST committee topology")
    topology = read_component_topology(args.topology, args.topology_sha256, expected["chain_id"])
    pins = () if isinstance(topology.endpoints, PagedEndpoints) else topology.allowed_clients()
    transport = CommitteeTestTransport(topology.endpoints, pins)
    transport.allowed_at(parent)
supply = sum(row["balance"] for row in genesis["accounts"].values())

def snapshot(chain):
    state = chain._state
    balances = {name: row["balance"] for name, row in state["accounts"].items()}
    jobs = {name: {"status": job["status"], "escrow": job["escrow"]}
            for name, job in state.get("compute", {}).get("jobs", {}).items()}
    escrow = sum(job["escrow"] for job in jobs.values())
    if sum(balances.values()) + escrow != supply:
        raise ValueError("TEST supply failed to reconcile")
    funding = state.get(roster_funding.FIELD)
    collector = genesis.get("native_fees", {}).get("collector")
    return {"head": duties._head(chain), "balances": balances, "escrow": escrow, "jobs": jobs,
            "fees_collector": collector, "fees_collector_balance": balances.get(collector),
            "roster_liabilities": None if funding is None else funding["outstanding"],
            "settled_roster_payments": None if funding is None else funding["settled_count"],
            "validator_payees": state.get("validator_payees"),
            "selection_epoch": state.get(committee.FIELD, {}).get("selection_epoch"),
            "committee_roles": sorted(state["validators"]), "quorum": chain.quorum}

opening = snapshot(parent)
previous = opening
meta = {"scope": "exact public TEST certificate and ledger replay", "opening": opening,
        "terminal": expected, "test_supply": supply,
        "topology_sha256": args.topology_sha256 if transport is not None else None,
        "independent_operator_verified": False}
streaming = "EXACT_N" in os.environ
if streaming:
    from exact_history import HistoryWriter
    from exact_ladder import geometry, require
    require(geometry(int(os.environ["EXACT_N"]))["terminal"] == expected["height"], "wrong exact terminal")
    rows = HistoryWriter(sys.stdout.buffer, meta)
else:
    rows = []
for height in range(1, expected["height"] + 1):
    seal = read(parent, height)
    advanced = verify_certified(parent, seal)
    block = seal["native_block"]
    # Recompute per-block bindings from the independent public replay, including
    # fields not covered by a terminal checkpoint or retention percentiles.
    row = report["blocks"][height-1]
    proposal = proof_components.prepare({"source": "peer-sync", "seal": seal}, "seal",
                                        proof_components.anchor(parent))
    expected_fields = {
        "checkpoint": checkpoint(advanced), "proof_wire_bytes": proposal.wire_bytes,
        "outgoing": sorted(parent._state["validators"]), "resulting": sorted(advanced._state["validators"]),
        "election_epoch": advanced._state[committee.FIELD]["selection_epoch"],
        "eligible": advanced._state[committee.FIELD]["registry"]["count"],
        "prevote_signers": sorted(seal["prevotes"]["signatures"]),
        "precommit_signers": sorted(seal["precommits"]["signatures"]),
        "application_signers": sorted(block["certificate"]),
    }
    if any(row[key] != value for key, value in expected_fields.items()):
        raise ValueError(f"TEST evidence disagrees with certified block {height}")
    if transport is not None:
        for transaction in block["body"]["transactions"]:
            transport.check_intent(parent, transaction)
        transport.allowed_at(advanced)
    seen = list(duties._duties(parent, seal, advanced.tip))
    after = snapshot(advanced)
    balances = {name: after["balances"].get(name, 0) - previous["balances"].get(name, 0)
                for name in previous["balances"].keys() | after["balances"].keys()}
    rows.append({"height": height, "after": after, "balance_changes": balances,
                 "pending_intents": None, "actual_missed_duties": None,
                 "included_duties": seen,
                 "assigned_roles_without_included_vote": sorted(set(previous["committee_roles"]) -
                                                                {row["validator"] for row in seen}),
                 "transaction_kinds": [entry["body"]["kind"] for entry in block["body"]["transactions"]]})
    previous = after
    parent = advanced

if duties._head(parent) != expected:
    raise ValueError("terminal checkpoint did not match")
if streaming:
    rows.finish()
else:
    print(json.dumps(dict(meta, transitions=rows), sort_keys=True, separators=(",", ":"), ensure_ascii=True))
