"""Check a fresh frozen-workload producer history without signer custody."""

from argparse import ArgumentParser
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import os
import re
from time import perf_counter_ns

from cryptogenesis import wallet
from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from cryptogenesis.ledger import LedgerError, PQ_ONLY_ALGORITHMS
from cryptogenesis.wallet_storage import regular_fd
from qualification.agijobmanager_head_to_head import native_lifecycle as workload
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, restore, seal_reader
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeStore

from deployment_check import RELEASE_INPUT_SHA256, RELEASE_OUTPUT_SHA256, check_deployment


REFERENCE_GENESIS_SHA256 = "16c6368c91333c7fbb7a012b2c0e2cd7a142491eb9759896ef892606e019690e"
REFERENCE_REPORT_SHA256 = "df892791c6e06e3a44f02d51f2994b0248e86a0b325e2cc316a32056d6b01c36"
PLAN_CALLS = 28
CHECKPOINT_KEYS = {"height", "chain_id", "block_id", "state_root"}
CALL_FIELDS = (
    "label", "role", "authorization", "nonce_before", "nonce_after", "native_message_gas",
    "geth_transaction_gas", "fee_test_atomic", "released_reservation_test_atomic", "output", "outcome", "normalized_logs",
)


def pinned_json(path, expected):
    if not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("expected a retained lowercase SHA-256 digest")
    with os.fdopen(regular_fd(path, private=False), "rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or sha256(raw).hexdigest() != expected:
        raise ValueError(f"pinned JSON differs: {path.name}")
    return loads(raw)


def public_policy_keys(genesis):
    policies = [row["policy"] for row in genesis["accounts"].values()]
    policies.extend(genesis["validators"].values())
    policies.extend(genesis["governors"].values())
    policies.extend(genesis["evolution_registry"]["reviewers"].values())
    keys = []
    for policy in policies:
        if set(policy["keys"]) != set(PQ_ONLY_ALGORITHMS):
            raise ValueError("genesis policy differs from the required two post-quantum families")
        keys.extend(policy["keys"].values())
    if len(keys) != len(set(keys)):
        raise ValueError("genesis reused a key across fixture roles")
    return set(keys)


def economic_projection(report, genesis):
    """Remove chain identities while retaining events, gas, fees and economic results."""
    calls = report["calls"]
    base_unix = calls[0]["certified_unix"]
    base_slot = calls[0]["slot"]
    collector = genesis["native_fees"]["collector"]

    def relative(value):
        return value - base_unix if value else None

    def call_projection(row):
        fees = row["native_fee_credits_and_debits_test_atomic"]
        if len(fees) != 2 or collector not in fees or fees[collector] <= 0:
            raise ValueError("native fee distribution differs from the frozen sender/collector topology")
        charged = [amount for account, amount in fees.items() if account != collector]
        return {**{key: row[key] for key in CALL_FIELDS},
                "relative_unix": relative(row["certified_unix"]), "relative_slot": row["slot"] - base_slot,
                "fee_split": {"collector": fees[collector], "sender": charged[0]}}

    pending = report["pending"]
    terminal = report["terminal"]
    employer, agent, payout, duration, accepted_at, *flags = terminal["accepted_job"]
    if employer == agent:
        raise ValueError("the accepted job must have different employer and agent identities")
    accepted, approved, disapproved, last_approved, last_disapproved = terminal["validation"]
    projected_terminal = {
        **terminal,
        "accepted_job": ["employer", "agent", payout, duration, relative(accepted_at), *flags],
        "validation": [accepted, approved, disapproved, relative(last_approved), relative(last_disapproved)],
        "deadlines": [relative(value) for value in terminal["deadlines"]],
    }
    return {"calls": [call_projection(row) for row in calls],
            "pending": {**pending, "deadlines": [relative(value) for value in pending["deadlines"]]},
            "terminal": projected_terminal, "native_fee_test_atomic": report["native_fee_test_atomic"]}


class ReplayHistory(NativeHistory):
    """Retain the authenticated pre-terminal ledger for fail-closed controls."""

    def __init__(self, genesis, chain_id, read_seal, terminal_height):
        super().__init__(genesis, chain_id, read_seal, retain_blocks=False)
        self.terminal_height = terminal_height
        self.penultimate = None

    def advance(self, height, expected_tip, **kwargs):
        result = super().advance(height, expected_tip, **kwargs)
        if height == self.terminal_height - 1:
            self.penultimate = self.ledger
        return result


def finality_controls(history, terminal, opening):
    parent = history.penultimate
    if parent is None:
        raise ValueError("no authenticated pre-terminal state retained")
    seal = history.read_seal(terminal["height"])
    old_parent = state_head(parent)
    results = {}
    for name in ("insufficient_precommits", "insufficient_native_certificate", "missing_native_signature_family"):
        changed = deepcopy(seal)
        bundle = (changed["precommits"]["signatures"] if name == "insufficient_precommits" else
                  changed["native_block"]["certificate"])
        seat = sorted(bundle)[0]
        if name == "missing_native_signature_family":
            del bundle[seat][PQ_ONLY_ALGORITHMS[0]]
        else:
            del bundle[seat]
        try:
            verify_certified(parent, changed)
        except LedgerError as error:
            results[name] = str(error)
        else:
            raise ValueError(f"the finality validator accepted {name}")
        if state_head(parent) != old_parent:
            raise ValueError("a rejected seal changed the authenticated pre-terminal state")

    incorrect_floor = {**opening, "block_id": terminal["block_id"]}
    try:
        history.advance(terminal["height"], terminal["block_id"], checkpoint=incorrect_floor)
    except LedgerError as error:
        results["mismatched_retained_witness_checkpoint"] = str(error)
    else:
        raise ValueError("verification accepted a conflicting retained checkpoint")
    if state_head(history.ledger) != terminal:
        raise ValueError("the rejected checkpoint changed the previously verified terminal state")
    return results


def restore_observer(genesis, terminal, read, destination):
    tick, start = perf_counter_ns(), workload.process_resources()

    def missing(height):
        raise LedgerError("deliberately withheld first certified seal")

    with closing(NativeHistory(genesis, terminal["chain_id"], missing, retain_blocks=False)) as history:
        try:
            restore(history, terminal["height"], terminal["block_id"], destination)
        except LedgerError as error:
            withheld = str(error)
        else:
            raise ValueError("fresh observer restoration succeeded with no committed history")
        if history.ledger.height != 0 or destination.exists():
            raise ValueError("incomplete history left a partially published observer")

    with closing(NativeHistory(genesis, terminal["chain_id"], read, retain_blocks=False)) as history:
        restore(history, terminal["height"], terminal["block_id"], destination)
        with closing(StandardNativeStore(destination, genesis, crypto=history.ledger.crypto)) as reopened:
            if reopened._pinned_validator is not None or state_head(reopened.ledger) != terminal:
                raise ValueError("the restored keyless store did not preserve the pinned state across reopen")
    return {"status": "PASS_FRESH_KEYLESS_OBSERVER_AND_REOPEN", "missing_prefix_rejected": withheld,
            "terminal": terminal, **workload.elapsed_resources(tick, start)}


def _arguments():
    parser = ArgumentParser(description=__doc__)
    for name in ("history", "prior-genesis", "prior-report", "opening", "binding", "terminal", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("opening", "binding", "terminal"):
        parser.add_argument("--" + name + "-sha256", required=True)
    parser.add_argument("--approved-plan-sha256", required=True)
    parser.add_argument("--release-input", type=Path)
    parser.add_argument("--release-output", type=Path)
    parser.add_argument("--restore-observer", type=Path)
    args = parser.parse_args()
    if bool(args.release_input) != bool(args.release_output):
        parser.error("use both --release-input and --release-output for exact deployment checks")
    return args


def main():
    args = _arguments()
    if args.output.exists() or args.output.resolve().is_relative_to(args.history.resolve()):
        raise ValueError("use a new verification output outside the archived history")
    if args.restore_observer and (args.restore_observer.exists()
            or args.restore_observer.resolve().is_relative_to(args.history.resolve())
            or args.restore_observer.resolve() == args.output.resolve()):
        raise ValueError("use a new observer path outside the archived history")
    reference_genesis = pinned_json(args.prior_genesis, REFERENCE_GENESIS_SHA256)
    reference_report = pinned_json(args.prior_report, REFERENCE_REPORT_SHA256)
    opening = pinned_json(args.opening, args.opening_sha256)
    binding = pinned_json(args.binding, args.binding_sha256)
    terminal = pinned_json(args.terminal, args.terminal_sha256)
    genesis = wallet.read_json(args.history / "genesis.json")
    if (set(opening) != CHECKPOINT_KEYS or set(terminal) != CHECKPOINT_KEYS
            or type(opening["height"]) is not int or type(terminal["height"]) is not int
            or not 1 <= opening["height"] <= 100
            or terminal["height"] - opening["height"] != PLAN_CALLS
            or opening["chain_id"] != terminal["chain_id"]):
        raise ValueError("opening and terminal pins do not describe the frozen workload")
    keys = public_policy_keys(genesis)
    if ("financial_authority" in genesis or opening["chain_id"] == digest("genesis", reference_genesis)
            or keys & public_policy_keys(reference_genesis)):
        raise ValueError("verification requires a fresh valueless chain and distinct role keys")
    public = args.history / "seals"
    if set(entry.name for entry in public.iterdir()) != {
            f"{height:08d}.json" for height in range(1, terminal["height"] + 1)}:
        raise ValueError("public certificate set must exactly cover genesis through the trusted terminal checkpoint")
    read = seal_reader(public)
    frozen, geth = workload.references()
    tick, start = perf_counter_ns(), workload.process_resources()
    deployment = None
    with closing(ReplayHistory(genesis, opening["chain_id"], read, terminal["height"])) as history:
        plan = workload.prepare(history, opening, binding, frozen, geth)
        plan_digest = sha256(canonical(plan) + b"\n").hexdigest()
        if plan_digest != args.approved_plan_sha256:
            raise ValueError("reconstructed plan differs from the prospectively pinned producer workload")
        if args.release_input:
            deployment = check_deployment(history, binding, args.history,
                pinned_json(args.release_input, RELEASE_INPUT_SHA256), pinned_json(args.release_output, RELEASE_OUTPUT_SHA256))
        report = workload.verify(history, plan, terminal, frozen, geth)
        replay_resources = workload.elapsed_resources(tick, start)
        projection = economic_projection(report, genesis)
        prior_projection = economic_projection(reference_report, reference_genesis)
        if canonical(projection) != canonical(prior_projection):
            different = [key for key in projection if projection[key] != prior_projection[key]]
            raise ValueError("economic projection differs from the frozen native run: " + ", ".join(different))
        controls = finality_controls(history, terminal, opening)

    result = {"schema": "sovereign.acceleration.signed-producer-keyless/v1",
              "status": "PASS_FRESH_SIGNED_WORKLOAD_KEYLESS", "scope": "Local stock-worker replay without signer files.",
              "old_genesis_sha256": REFERENCE_GENESIS_SHA256, "old_report_sha256": REFERENCE_REPORT_SHA256,
              "new_genesis_canonical_sha256": sha256(canonical(genesis)).hexdigest(),
              "new_chain_id": opening["chain_id"], "distinct_public_policy_keys": len(keys),
              "public_certificate_count": terminal["height"], "matched_call_count": len(report["calls"]),
              "normalized_economic_sha256": sha256(canonical(projection)).hexdigest(),
              "raw_keyless_economic_report": report, "keyless_replay_resources": replay_resources,
              "finality_controls": controls}
    if deployment:
        result["keyless_deployment_check"] = deployment
    if args.restore_observer:
        result["restoration"] = restore_observer(genesis, terminal, read, args.restore_observer)
    wallet.write_json(args.output, result)
    print(json.dumps({"status": result["status"], "certificates": result["public_certificate_count"],
                      "calls": result["matched_call_count"], "economic_sha256": result["normalized_economic_sha256"]}))


if __name__ == "__main__":
    main()
