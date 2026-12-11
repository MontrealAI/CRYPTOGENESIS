"""Replay the certified TEST prefix and reconcile public application duties by identity."""

import json
from pathlib import Path
import sys

from cryptogenesis import ledger, wallet
from qualification import proof_components as proofs
from qualification.consensus_scale_ramp import checkpoint
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger


root = Path(sys.argv[1])
chain = StandardNativeLedger(wallet.read_json(root / "genesis.json"))
assert chain.committee_test
summary = {"scheduled": set(), "performed": set(), "certificate_included": set()}
counts = {"scheduled_duties": 0, "performed_duties": 0, "certificate_included_duties": 0,
          "without_matching_application_duty": 0}
all_included = set()
covered = 0
queued = wallet.read_json(root / "handoff-intake.json") if (root / "handoff-intake.json").is_file() else None
handoff = None
settled = []
for entry in sorted((root / "seals").iterdir()):
    assert int(entry.name) == chain.height + 1
    seal = proofs.load(entry, "seal", proofs.anchor(chain))["seal"]
    advanced = verify_certified(chain, seal)
    block = seal["native_block"]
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
                  "certified_duty_heights": covered, "counts": counts, "handoff": handoff, "queued_17_test": settled,
                  "duty_identities": {name: sorted(values) for name, values in summary.items()}}, indent=2))
