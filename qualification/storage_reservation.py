"""Certify real contract registrations across a reviewed native storage expansion."""

from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from subprocess import check_output
import json

from cryptogenesis import application_storage as storage, evolution_archive, evolution_constitution
from cryptogenesis import delayed_settlement, evolution_registry as registry, ledger, sdk, state_pages, wallet
from cryptogenesis.partitioned_state import _key
from cryptogenesis.codec import digest
from qualification import capability_capacity
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign as jobs, native, omega_assets, omega_campaign


def _reservation(contracts):
    return {"profile": storage.PROFILE, "pages": contracts + 1,
            "reserved_bytes": contracts * state_pages.RECORD_RESERVES["contracts"] + state_pages.RECORD_RESERVES["jobs"]}


def _unchanged(state):
    # Governance sequence, technology descriptors and reservation are expected to advance.
    return {key: deepcopy(value) for key, value in state["compute"].items() if key != "storage"}, state["accounts"]


def qualify(output, *, initial=48, expanded=64):
    root = Path(__file__).resolve().parents[1]
    revision = check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if not 1 <= initial < expanded < storage.MAX_PAGES:
        raise ValueError("select increasing capacities within this tested physical profile")
    files = ("cryptogenesis/application_storage.py", "cryptogenesis/evolution_registry.py",
             "cryptogenesis/evolution_archive.py", "cryptogenesis/ledger.py", "qualification/storage_reservation.py")
    source = {name: sha256((root / name).read_bytes()).hexdigest() for name in files}
    evidence = digest("valueless-storage-review-inputs-v1", source)
    dependencies = digest("valueless-storage-dependencies-v1", sha256((root / "pyproject.toml").read_bytes()).hexdigest())
    output.mkdir(parents=True, exist_ok=False)
    seals = output / "seals"
    seals.mkdir()
    crypto, validators, keys, genesis = jobs.material()
    omega_campaign.policies(genesis)
    actor = capability_capacity.ACTOR
    genesis["accounts"][actor]["balance"] = 2_000_000
    genesis["native_compute"]["storage"] = _reservation(initial)
    baseline = {**registry.BASE, storage.COMPONENT: storage.GENESIS}
    reviewers = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in baseline}
    genesis[registry.FIELD] = {
        "active": {name: registry.descriptor(impl, revision, dependencies, evidence, evidence)
                   for name, impl in baseline.items()},
        "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in reviewers.items()},
        "history": evolution_archive.PROFILE, "constitution": evolution_constitution.pin()}
    wallet.write_json(output / "genesis.json", genesis)
    fixture = SealingFixture(StandardNativeLedger(genesis, crypto), validators, keys)
    guards = []
    physical = capability_capacity._sources()

    def include(envelope):
        fixture.include(envelope)
        wallet.write_json(seals / f"{fixture.ledger.height:08d}.json", fixture.seals[-1])
        fixture.seals.clear()

    def refusal(name, operation):
        try:
            operation()
        except ledger.LedgerError:
            guards.append(name)
        else:
            raise AssertionError("native guard permitted " + name)

    def signed_compute(principal, data):
        body = fixture.ledger.transaction("compute", principal, data, valid_for=1)
        return ledger.envelope(body, wallet.sign_message(crypto, keys[principal], ledger.tx_message(body)))

    def register(number):
        description = capability_capacity.document(number, *physical)
        intent = omega_assets.prepare(fixture.ledger, actor, "register", number, {"description": description})["proposal"]
        return signed_compute(actor, intent["payload"])

    def job(phase):
        principal, data = jobs.commands(phase, 0, genesis)
        include(signed_compute(principal, {"action": phase, "input": data}))

    def motion(size):
        cap = _reservation(size)
        return storage.prepare(fixture.ledger, pages=cap["pages"], reserved_bytes=cap["reserved_bytes"],
                               source=revision, dependencies=dependencies, evidence=evidence)

    job("job_commission")
    for number in range(1, initial + 1):
        include(register(number))
    expected = fixture.ledger
    if len(expected.state["compute"]["contracts"]) != initial or int(sdk.native_supply(expected)["job_escrow"]) != jobs.REWARD:
        raise AssertionError("original reservation did not hold real contracts and funded escrow")
    refusal("one above initial contract capacity", lambda: expected.prepare_block([register(initial + 1)]))
    refusal("unchanged reservation", lambda: motion(initial))
    refusal("beyond installed physical envelope", lambda: motion(storage.MAX_PAGES))
    plan = motion(expanded)
    approvals = {seat: wallet.sign_message(crypto, keys[seat], ledger.tx_message(plan))
                 for seat in sorted(expected.state["governors"])[:expected.quorum]}
    review = wallet.sign_message(crypto, reviewers[storage.COMPONENT], ledger.proof_message(plan))
    def authorize(votes, signature):
        return ledger.envelope(plan, approvals=votes, proof=signature)
    wrong = wallet.sign_message(crypto, reviewers["storage"], ledger.proof_message(plan))
    refusal("wrong independent domain key", lambda: expected.prepare_block([authorize(approvals, wrong)]))
    minority = dict(list(approvals.items())[:expected.quorum - 1])
    refusal("insufficient governor quorum", lambda: expected.prepare_block([authorize(minority, review)]))
    signed = authorize(approvals, review)
    before = _unchanged(expected.state)
    previous_supply = sdk.native_supply(expected)
    outgoing = state_head(expected)
    include(signed)
    activated = fixture.ledger
    if (before != _unchanged(activated.state) or sdk.native_supply(activated) != previous_supply
            or activated.compute_config()["storage"] != _reservation(expanded)):
        raise AssertionError("reservation transition altered economic obligations, assets or ownership")
    native.validate_snapshot(activated, activated.state, activated.height)
    incoming = state_head(activated)
    refusal("replayed predecessor motion", lambda: activated.prepare_block([signed]))
    refusal("contraction", lambda: motion(initial))
    for number in range(initial + 1, expanded + 1):
        include(register(number))
    refusal("one above expanded capacity", lambda: fixture.ledger.prepare_block([register(expanded + 1)]))
    for phase in jobs.PHASES[1:]:
        job(phase)
    # Two disconnected clients propose different payments on the same native nonce.
    # Physical shard placement supplies no independent monetary finality.
    origin = fixture.ledger
    source_slot = _key("accounts", actor)[0] >> 4
    recipients = [name for name in sorted(origin.state["accounts"])
                  if name != actor and _key("accounts", name)[0] >> 4 != source_slot][:2]
    bundles = []
    for name in recipients:
        payment = origin.transaction("transfer", actor, {"to": name, "amount": 1}, valid_for=5)
        envelope = ledger.envelope(payment, wallet.sign_message(crypto, keys[actor], ledger.tx_message(payment)))
        bundles.append(delayed_settlement.pack(origin, envelope, keys[actor]))
    if len(bundles) != 2:
        raise AssertionError("two valid payees in a distinct physical prefix are required")
    wallet.write_json(output / "contending-payments.json", bundles)
    include(bundles[0]["packet"])
    refusal("duplicate canonical payment", lambda: fixture.ledger.prepare_block([bundles[0]["packet"]]))
    refusal("conflicting payment with same nonce", lambda: fixture.ledger.prepare_block([bundles[1]["packet"]]))
    terminal = state_head(fixture.ledger)
    wallet.write_json(output / "pins.json", terminal)
    replay = NativeHistory(genesis, terminal["chain_id"], seal_reader(seals), retain_blocks=False)
    restored, _ = replay.advance(terminal["height"], terminal["block_id"])
    if state_head(restored) != terminal or sdk.native_supply(restored) != sdk.native_supply(fixture.ledger):
        raise AssertionError("cold certified replay differs from the terminal native ledger")
    native.validate_snapshot(restored, restored.state, restored.height)
    row = restored.state["compute"]["jobs"]["verification-0"]
    if len(restored.state["compute"]["contracts"]) != expanded or row["status"] != "settled" or row["escrow"] != 0:
        raise AssertionError("the enlarged native store did not preserve the complete job settlement")
    delayed_pin = delayed_settlement.pins(restored)
    outcomes = [delayed_settlement.recover(output, delayed_pin, bundle)["status"] for bundle in bundles]
    if outcomes != ["certified", "nonce-consumed"]:
        raise AssertionError("wrong cross-partition receipt reconciliation: " + repr(outcomes))
    return {"schema": "sov.governed-application-storage-qualification.v1", "source": revision,
            "input_hashes": source, "opening_reservation": _reservation(initial), "successor_reservation": _reservation(expanded),
            "outgoing": outgoing, "incoming": incoming, "terminal": terminal, "certified_blocks": terminal["height"],
            "registered_contracts_before": initial, "registered_contracts_after": expanded,
            "escrow_during_expansion": jobs.REWARD, "subsequent_job_status": row["status"],
            "terminal_supply": sdk.native_supply(restored), "refusals": guards,
            "cross_partition_payment": {"source_slot": source_slot,
                                       "recipient_slots": [_key("accounts", name)[0] >> 4 for name in recipients],
                                       "same_nonce_outcomes": outcomes},
            "scope": "one host, distinct test keys, no externally operated quorum"}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(qualify(args.destination), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
