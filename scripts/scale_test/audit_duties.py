"""Replay the certified TEST prefix and reconcile public application duties by identity."""

import json
from pathlib import Path
import sys

from cryptogenesis import ledger, wallet, native_committee_handoff as election, validator_registry_governance as registry
from qualification import proof_components as proofs
from qualification.consensus_scale_ramp import checkpoint
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger


if not __debug__:
    raise RuntimeError("duty replay requires assertion checks")
root = Path(sys.argv[1])
chain = StandardNativeLedger(wallet.read_json(root / "genesis.json"))
assert chain.committee_test
summary = {"scheduled": set(), "performed": set(), "certificate_included": set()}
counts = {"scheduled_duties": 0, "performed_duties": 0, "certificate_included_duties": 0,
          "without_matching_application_duty": 0}
all_included = set()
covered = 0
verified_heights = []
elections = []
retirements = []
rotations = []
following_signers = {}
queued = wallet.read_json(root / "handoff-intake.json") if (root / "handoff-intake.json").is_file() else None
handoff = None
settled = []
for entry in sorted((root / "seals").iterdir()):
    assert int(entry.name) == chain.height + 1
    seal = proofs.load(entry, "seal", proofs.anchor(chain))["seal"]
    advanced = verify_certified(chain, seal)
    block = seal["native_block"]
    for tx in block["body"]["transactions"]:
        if tx["body"]["kind"] != ledger.SOV_DYNAMIC_ROSTER_OPERATION:
            continue
        change = tx["body"]["payload"]["change"]
        if change["kind"] == election.ROTATE:
            elections.append({"epoch": change["selection_epoch"], "height": advanced.height,
                              "outgoing": sorted(chain._state["validators"]),
                              "incoming": sorted(advanced._state["validators"]), "tip": advanced.tip})
        if change["kind"] == registry.EXIT:
            retirements.append([advanced.height, change["role"]])
        if change["kind"] == registry.ROTATE_TEST_KEYS:
            rotations.append([advanced.height, change["role"]])
    if rotations and advanced.height == rotations[-1][0] + 1:
        following_signers[rotations[-1][1]] = rotations[-1][1] in block["certificate"]
    if queued:
        old, new = sorted(chain._state["validators"]), sorted(advanced._state["validators"])
        if old == queued["old_committee"] and new == queued["new_committee"] and handoff is None:
            assert queued["source_role"] in old and queued["source_role_remains_assigned"] == (queued["source_role"] in new)
            handoff = {"height": advanced.height, "disjoint": set(new).isdisjoint(old)}
        if queued["signed_test_offer"] in block["body"]["transactions"]:
            intent = queued["signed_test_offer"]["body"]
            assert intent["kind"] == "transfer" and intent["actor"] == "alice"
            assert intent["payload"]["to"] == "bob" and intent["payload"]["amount"] == 17
            settled.append(advanced.height)
    included = set(block["certificate"])
    all_included.update(included)
    observed = root / "duties" / (entry.name + ".json")
    if observed.is_file():
        covered += 1
        verified_heights.append(advanced.height)
        row = wallet.read_json(observed)
        scheduled = set(chain._state["validators"])
        proposal = ledger.block_id(block["body"])
        assert (row["height"], row["parent"], row["proposal"]) == (advanced.height, chain.tip, proposal)
        assert row["scheduled"] == sorted(scheduled) and row["included"] == sorted(included)
        for role, signatures in row["performed_outbox"].items():
            assert role in scheduled
            chain.validate_vote(block["body"], {"validator": role, "block_id": proposal, "signatures": signatures})
        performed = set(row["performed_outbox"]) | included
        assert row["without_matching_application_duty"] == sorted(scheduled - performed)
        summary["scheduled"].update(scheduled)
        summary["performed"].update(performed)
        summary["certificate_included"].update(included)
        counts["scheduled_duties"] += len(scheduled)
        counts["performed_duties"] += len(performed)
        counts["certificate_included_duties"] += len(included)
        counts["without_matching_application_duty"] += len(scheduled - performed)
    chain = advanced

print(json.dumps({"scope": "keyless certificate replay and public application duty reconciliation",
                  "checkpoint": checkpoint(chain), "application_signers_in_certified_prefix": sorted(all_included),
                  "observed_heights": verified_heights, "verified_elections": elections,
                  "exit_events": retirements, "key_events": rotations, "successor_signed": following_signers,
                  "certified_duty_heights": covered, "counts": counts, "handoff": handoff, "queued_17_test": settled,
                  "duty_identities": {name: sorted(values) for name, values in summary.items()}}, indent=2))
