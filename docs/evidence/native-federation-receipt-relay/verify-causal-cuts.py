"""Find independently verified intermediate cuts in a public receipt-relay archive."""

from pathlib import Path
import sys

from cryptogenesis import native_federation as federation, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import LedgerError
from qualification import proof_components as proofs
from qualification.component_consensus import ComponentCrypto
from qualification.consensus_scale_ramp import checkpoint, source_identity
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger


def replay(public, provider, expected, recorded_events=None):
    pin = wallet.read_json(public / "public-pins.json")
    if digest("test-federation-checkpoints-v1", pin) != expected:
        raise LedgerError("archive differs from the retained federation pin")
    registry = pin["registry"]
    chains, events = [], []
    for slot, end in enumerate(pin["cuts"]["terminal"]["checkpoints"]):
        domain = public / f"domain-{slot:04}"
        chain = StandardNativeLedger(wallet.read_json(domain / "genesis.json"), ComponentCrypto(provider))
        observed = [chain]
        for height in range(1, end["height"] + 1):
            folder = domain / "seals" / f"{height:08d}"
            seal = proofs.load(folder, "seal", proofs.anchor(chain))["seal"]
            chain = verify_certified(chain, seal)
            observed.append(chain)
            events.append([(folder / "manifest.json").stat().st_mtime_ns, slot, height])
        if checkpoint(chain) != end:
            raise LedgerError("domain does not reach its retained terminal checkpoint")
        chains.append(observed)
    if recorded_events is not None:
        if sorted((slot, height) for _, slot, height in recorded_events) != sorted(
                (slot, height) for _, slot, height in events):
            raise LedgerError("retained observation order differs from the certified archive inventory")
        events = recorded_events
    events = sorted(events)
    heads = [0] * len(chains)
    cuts, consistent, skipped = {}, 0, 0
    for _, slot, height in events:
        if height != heads[slot] + 1:
            raise LedgerError("archive observation times are inconsistent with local certification order")
        heads[slot] = height
        states = [chain[height] for chain, height in zip(chains, heads, strict=True)]
        try:
            balances = federation.reconcile(states, registry)
        except LedgerError as error:
            if "lacks its matching certified source reservation" not in str(error) and "lacks its required certified destination decision" not in str(error):
                raise
            skipped += 1
            continue
        consistent += 1
        if balances["application_escrow"] and balances["in_transit"] and "job_escrow_and_in_transit" not in cuts:
            cuts["job_escrow_and_in_transit"] = {"checkpoints": [checkpoint(chain) for chain in states], "conservation": balances}
        if sum(heads) == len(events):
            cuts["terminal"] = {"checkpoints": [checkpoint(chain) for chain in states], "conservation": balances}
    if "job_escrow_and_in_transit" not in cuts or cuts.get("terminal") != pin["cuts"]["terminal"]:
        raise LedgerError("could not establish both a mixed interim cut and the exact terminal accounting")
    source, tree = source_identity()
    return {"source": source, "tree": tree, "pin": expected, "archive_observation_cuts_reconciled": consistent,
            "noncausal_observation_cuts_excluded": skipped, "observed_order": events, "cuts": cuts}


if __name__ == "__main__":
    event_order = wallet.read_json(Path(sys.argv[4]))["observed_order"] if len(sys.argv) > 4 else None
    print(canonical(replay(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], event_order)).decode())
