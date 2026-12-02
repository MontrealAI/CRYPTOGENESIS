"""Certify, archive and replay valueless in-place profile admission on one native ledger."""

from argparse import ArgumentParser
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import ledger, profile_progression as rules, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.ledger import block_id
from qualification.checkpoint_sync import page_name, restore_ledger
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.omega_commerce_gate import committee
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import native, native_sdk, omega_assets, omega_campaign, omega_commerce, omega_meter
from sovereign_compute.batch_campaign import commands, material
from sovereign_compute.native_campaign import AS_OF, _snapshot


PLAN = {
    "scope": "locally administered valueless qualification",
    "compute": "preserve every funded account, native policy, nonce and monetary base unit",
    "commerce": "preserve the entire active Compute state including the open Job and its funded escrow",
    "recovery": "replay every certified round and restore an independently pinned witness checkpoint",
}


def enroll(genesis, crypto):
    policies = omega_campaign.policies(genesis)["native_compute"]
    policies.update(omega_commerce=omega_commerce.PROFILE, omega_usage=omega_meter.PROFILE)
    keys = {stage: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for stage in rules.STAGES}
    genesis[rules.FIELD] = {stage: ledger.make_policy(pair.values()) for stage, pair in keys.items()}
    return keys


def endorsement(chain, stage, release, evidence, reviewer, governors):
    payload = {"stage": stage, "release": release, "evidence": evidence,
               "parent": chain.tip, "state_root": chain.state_commitment()}
    body = chain.transaction(rules.KIND, "governance", payload, valid_for=1)
    proof = wallet.sign_message(chain.crypto, reviewer, ledger.proof_message(body))
    approvals = {name: wallet.sign_message(chain.crypto, pair, ledger.tx_message(body)) for name, pair in governors.items()}
    return ledger.envelope(body, proof=proof, approvals=approvals)


def compare_transition(before, after, stage):
    old = before.state
    new = after.state
    log = new[rules.HISTORY]
    if (not log or log[-1]["stage"] != stage or log[-1]["parent"] != before.tip
            or log[-1]["state_root"] != before.state_commitment() or log[-1]["height"] != after.height
            or after.chain_id != before.chain_id or after.height != before.height + 1):
        raise ValueError("stage transition lost its certified predecessor")
    old[rules.HISTORY].append(log[-1])
    old["epoch"] += 1
    old["governance_nonce"] += 1
    if stage == "compute":
        if "compute" in old:
            raise ValueError("core admission cannot replace existing Compute state")
        old["compute"] = {"contracts": {}, "jobs": {}, "grants": {}, "receipts": {},
                          "storage": deepcopy(before.genesis["native_compute"]["storage"])}
        for index, identity in enumerate(sorted(old["accounts"]), 1):
            old["accounts"][identity]["compute_id"] = index
    if old != new:
        raise ValueError("transition changed balances, authority, obligations or existing application state")


def verify(path, pins, witness_pin):
    from qualification.native_history import NativeHistory, seal_reader

    genesis = wallet.read_json(path / "genesis.json")
    archive = NativeHistory(genesis, pins["chain_id"], seal_reader(path / "seals"), retain_blocks=False)
    stages = []
    for height in range(1, pins["height"] + 1):
        before = archive.ledger.fork()
        seal = wallet.read_json(path / "seals" / f"{height:08d}.json")
        block = seal["native_block"]["body"]
        after, _ = archive.advance(height, block_id(block))
        for item in block["transactions"]:
            if item["body"]["kind"] == rules.KIND:
                stage = item["body"]["payload"]["stage"]
                evidence = wallet.read_json(path / (stage + "-review.json"))
                if (evidence != {"scope": PLAN["scope"], "criterion": PLAN[stage], "chain": before.chain_id,
                                 "stage": stage, "release": item["body"]["payload"]["release"], "parent": before.tip}
                        or digest("local-stage-review", evidence) != item["body"]["payload"]["evidence"]):
                    raise ValueError("local review file differs from the exact stage endorsement")
                compare_transition(before, after, stage)
                stages.append(stage)
                if stage == "commerce" and native.locked_supply(after.state) != 15:
                    raise ValueError("commerce admission did not preserve the funded Job")
    chain = archive.ledger
    if (stages != list(rules.STAGES) or chain.tip != pins["tip"] or chain.state_commitment() != pins["root"]
            or chain.chain_id != pins["chain_id"]):
        raise ValueError("certified continuation differs from the supplied terminal pins")
    public = wallet.read_json(path / "witness-policy.json")
    checkpoint = wallet.read_json(path / "checkpoint.json")
    state_manifest = wallet.read_json(path / "snapshot" / "manifest.json")
    restored, _ = restore_ledger(genesis, pins["chain_id"], public, witness_pin, checkpoint, state_manifest,
                                 lambda key: wallet.read_json(path / "snapshot" / "pages" / page_name(key)),
                                 at_unix=AS_OF + 1, minimum_height=chain.height)
    if restored.state != chain.state or restored.tip != chain.tip:
        raise ValueError("witness-restored state differs from replay through both profile admissions")
    supply = sum(account["balance"] for account in genesis["accounts"].values())
    held = native.locked_supply(chain.state)
    if supply != sum(account["balance"] for account in chain.state["accounts"].values()) + held:
        raise ValueError("native supply changed")
    asset = omega_assets.inspect(chain, 1, wallet.read_json(path / "asset.json"), account="sponsor-0")
    if not asset["principal"]["can_operate"]:
        raise ValueError("owner lost the operating right")
    return {"pins": pins, "stages": stages, "supply_base_units": str(supply),
            "outstanding_native_escrow": str(held), "asset": asset["id"], "historical_replay": True,
            "witness_restoration": True, "financial_activation": "held", "scope": PLAN["scope"]}


@contextmanager
def campaign_network(path, crypto, seats, keys, genesis, live):
    if not live:
        with committee(crypto, seats, keys, genesis, False) as fixture:
            yield fixture
        return
    initial = StandardNativeLedger(genesis, crypto)
    with TemporaryDirectory() as scratch, LiveNetwork(
            Path(scratch) / "peers", initial, {seat: keys[seat] for seat in seats}, tls=True) as network:
        network.start(seats)

        def include(packet):
            height = network.ledger.height + 1
            transition = packet["body"]["kind"] == rules.KIND and packet["body"]["payload"]["stage"] == "commerce"
            available = seats
            if transition:
                offline = seats[1]
                previous_pid = network.stop(offline)
                available = tuple(seat for seat in seats if seat != offline)
            accepted = submit(network.root / available[0], packet, standard=True)
            if not accepted["accepted"]:
                raise ValueError(accepted)
            seal = network.collect(height, available)
            if transition:
                if offline in seal["native_block"]["certificate"]:
                    raise ValueError("interrupted validator signed during the outage")
                network.start((offline,))
                recovered = network.status(offline, height)
                if (recovered["pid"] == previous_pid or recovered["tip"] != network.ledger.tip
                        or recovered["store_height"] != height or recovered["sources"].get(str(height)) != "peer-sync"):
                    raise ValueError("restarted validator did not rejoin the exact certified admission via peer sync")
                wallet.write_json(path / "operator-recovery.json", {
                    "scope": "local operator process observation", "seat": offline, "admission_height": height,
                    "certified_by": sorted(seal["native_block"]["certificate"]),
                    "recovered_to_tip": recovered["tip"], "persisted_height": recovered["store_height"],
                    "source": recovered["sources"][str(height)]})
            return seal

        yield lambda: network.ledger, include


def certify(path, release, *, live):
    path.mkdir(parents=True, mode=0o700)
    (path / "seals").mkdir()
    crypto, seats, keys, genesis = material()
    reviews = enroll(genesis, crypto)
    governors = {name: keys[name] for name in sorted(genesis["governors"])[:3]}
    wallet.write_json(path / "plan.json", PLAN)
    wallet.write_json(path / "genesis.json", genesis)
    document = {"schema": omega_assets.SCHEMA, "type": "software-instrument", "version": "v1",
                "rights": digest("valueless-instrument-rights", "operator can replay public continuity evidence"),
                "implementation": omega_assets.artifact_commitment(Path(__file__)),
                "capabilities": ["verify-monetary-continuity"]}
    wallet.write_json(path / "asset.json", document)
    seals = []
    with campaign_network(path, crypto, seats, keys, genesis, live) as (current, include):
        def send(packet):
            seal = include(packet)
            seals.append(seal)
            wallet.write_json(path / "seals" / f"{current().height:08d}.json", seal)

        def signed(kind, who, payload):
            body = current().transaction(kind, who, payload, valid_for=1)
            return ledger.envelope(body, wallet.sign_message(crypto, keys[who], ledger.tx_message(body)))

        def advance(stage):
            evidence = {"scope": PLAN["scope"], "criterion": PLAN[stage], "chain": current().chain_id,
                        "stage": stage, "release": release, "parent": current().tip}
            wallet.write_json(path / (stage + "-review.json"), evidence)
            send(endorsement(current(), stage, release, digest("local-stage-review", evidence), reviews[stage], governors))

        send(signed("transfer", "sponsor-0", {"to": "worker-0", "amount": 1}))
        advance("compute")
        actor, inputs = commands("job_commission", 0, genesis)
        send(signed("compute", actor, native_sdk.proposal(current(), actor, "job_commission", inputs)["payload"]))
        advance("commerce")
        proposal = omega_assets.prepare(current(), "sponsor-0", "register", 1, {"description": document})["proposal"]
        send(signed("compute", "sponsor-0", proposal["payload"]))
        pins = {"chain_id": current().chain_id, "height": current().height,
                "tip": current().tip, "root": current().state_commitment()}
        witness_pin = _snapshot(current(), seals, path)
    wallet.write_json(path / "pins.json", pins)
    wallet.write_json(path / "witness-pin.json", witness_pin)
    result = verify(path, pins, witness_pin)
    result["certification"] = "four local mTLS validator processes" if live else "in-process native seal fixture"
    if live:
        result["operator_recovery"] = wallet.read_json(path / "operator-recovery.json")
    wallet.write_json(path / "report.json", result)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("fixture", "live", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--release")
    parser.add_argument("--pins", type=Path)
    parser.add_argument("--witness-pin")
    args = parser.parse_args()
    if args.action == "verify":
        if not args.pins or not args.witness_pin:
            parser.error("supply the separately retained --pins and --witness-pin")
        result = verify(args.directory, wallet.read_json(args.pins), args.witness_pin)
    else:
        if not args.release:
            parser.error("certification requires the --release revision")
        result = certify(args.directory, args.release, live=args.action == "live")
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
