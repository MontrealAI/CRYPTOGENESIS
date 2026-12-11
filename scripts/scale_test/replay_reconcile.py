"""Reconcile public valueless TEST history. This script never opens a signer."""
import argparse
import json
from pathlib import Path

from cryptogenesis import codec, native_committee_handoff as committee, roster_funding, wallet
from qualification import validator_certificate_duties as duties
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
rows = []
for height in range(1, expected["height"] + 1):
    seal = read(parent, height)
    advanced = verify_certified(parent, seal)
    block = seal["native_block"]
    if transport is not None:
        for transaction in block["body"]["transactions"]:
            transport.check_intent(parent, transaction)
        transport.allowed_at(advanced)
    seen = list(duties._duties(parent, seal, advanced.tip))
    previous = rows[-1]["after"] if rows else opening
    after = snapshot(advanced)
    balances = {name: after["balances"].get(name, 0) - previous["balances"].get(name, 0)
                for name in previous["balances"].keys() | after["balances"].keys()}
    rows.append({"height": height, "after": after, "balance_changes": balances,
                 "pending_intents": None, "actual_missed_duties": None,
                 "included_duties": seen,
                 "assigned_roles_without_included_vote": sorted(set(previous["committee_roles"]) -
                                                                {row["validator"] for row in seen}),
                 "transaction_kinds": [entry["body"]["kind"] for entry in block["body"]["transactions"]]})
    parent = advanced

if duties._head(parent) != expected:
    raise ValueError("terminal checkpoint did not match")
print(json.dumps({"scope": "exact public TEST certificate and ledger replay", "opening": opening,
                      "terminal": expected, "test_supply": supply, "transitions": rows,
                      "topology_sha256": args.topology_sha256 if transport is not None else None,
                      "independent_operator_verified": False}, sort_keys=True, separators=(",", ":"), ensure_ascii=True))
