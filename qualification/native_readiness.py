"""Exercise sustained standard native finality and rebuild a keyless observer."""

from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, time

from cryptogenesis import archive, economics, genesis_ceremony, ledger, network, wallet
from cryptogenesis import history, history_renewal, submission
from cryptogenesis.codec import canonical
from cryptogenesis.node import NodeError, Store

from .distributed_peer import leader
from .live_admission import submit
from .live_admission_campaign import LiveNetwork
from .native_history import NativeHistory, restore, seal_reader
from .native_relay import PeerRelay
from .unified_network import StandardCrypto
from .unified_rules import StandardNativeLedger


def run(output, count, heights, *, sustained=False):
    backend = StandardCrypto()
    validators = tuple(f"validator-{index}" for index in range(1, count + 1))
    governors = tuple(f"governor-{index}" for index in range(1, count + 1))
    actors = ("payer", "collector", "recipient", "governor-successor", *validators, *governors)
    keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in actors}

    def policy(name, version=1):
        return ledger.make_policy(keys[name].values(), version=version)

    genesis = ledger.make_genesis(
        {name: {"balance": 5000 if name == "payer" else 0, "policy": policy(name)}
         for name in ("payer", "collector")},
        {name: policy(name) for name in validators}, "SOVEREIGN standard native qualification",
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=sustained,
        native_fees={"collector": "collector", "transfer": 2, "registration": 5},
        governors={name: policy(name) for name in governors},
    )
    start, checks = monotonic(), []

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})
        if not condition:
            raise ledger.LedgerError(name)

    initial = StandardNativeLedger(genesis, backend)
    with TemporaryDirectory(prefix="sovereign-standard-native-") as temporary:
        root = Path(temporary)
        with LiveNetwork(root / "peers", initial, {name: keys[name] for name in validators}, tls=True) as peers:
            candidate = {"schema": "cryptogenesis.genesis-candidate.v1", "chain_id": initial.chain_id,
                         "genesis": genesis, "ports": peers.endpoints}
            consents = [genesis_ceremony.approve(candidate, initial.chain_id, role, name, keys[name])
                        for role, names in (("owner", ("payer", "collector")), ("validator", validators),
                                            ("governor", governors)) for name in names]
            genesis_ceremony.seal(candidate, initial.chain_id, consents, output / "genesis")
            bundle = wallet.read_json(output / "genesis" / "consents.json")
            genesis_ceremony.verify_native_consents(initial, bundle)
            missing = {**bundle, "approvals": bundle["approvals"][:-1]}
            try:
                genesis_ceremony.verify_native_consents(initial, missing)
            except ValueError:
                check("incomplete genesis consent is refused", True)
            else:
                check("incomplete genesis consent is refused", False)
            try:
                network.Coordinator(output / "genesis")
            except NodeError as error:
                check("coordinated signing is fenced off for this genesis", "native round peer" in str(error))
            else:
                check("coordinated signing is fenced off for this genesis", False)

            peers.start(validators)
            ingress = root / "peers" / validators[-1]
            body = peers.ledger.transaction("sponsor_account", "payer",
                                            {"account": "recipient", "policy": policy("recipient"), "amount": 5})
            authorization = wallet.sign_message(backend, keys["payer"], ledger.tx_message(body))
            proof = wallet.sign_message(backend, keys["recipient"], ledger.proof_message(body))
            sponsored = ledger.envelope(body, authorization, proof)
            invalid = {**sponsored, "proof": {"ml-dsa-65": proof["ml-dsa-65"]}}
            check("missing family cannot enroll a sponsored account", not submit(ingress, invalid, standard=True)["accepted"])
            check("signed sponsorship enters native peer gossip", submit(ingress, sponsored, standard=True)["accepted"])
            peers.collect(1, validators)
            check("native quorum commits sponsorship and its exact registration fee",
                  peers.ledger.state["accounts"]["recipient"]["balance"] == 5
                  and peers.ledger.state["accounts"]["collector"]["balance"] == 5)

            offline = leader(validators, 0, 2)
            peers.stop(offline)
            survivors = tuple(role for role in validators if role != offline)
            body = peers.ledger.transaction("rotate_governor", "governance",
                                            {"governor": governors[0], "policy": policy("governor-successor", 2)})
            proof = wallet.sign_message(backend, keys["governor-successor"], ledger.proof_message(body))
            approvals = {name: wallet.sign_message(backend, keys[name], ledger.tx_message(body))
                         for name in governors[:peers.ledger.quorum]}
            incorrect = {name: wallet.sign_message(backend, keys[name], ledger.tx_message(body))
                         for name in validators[:peers.ledger.quorum]}
            check("native validator signatures cannot substitute for governance signatures",
                  not submit(ingress, ledger.envelope(body, proof=proof, approvals=incorrect), standard=True)["accepted"])
            check("governor rotation reaches validated native intake",
                  submit(ingress, ledger.envelope(body, proof=proof, approvals=approvals), standard=True)["accepted"])
            rotated = peers.collect(2, survivors)
            check("new round certifies governance rotation despite first leader outage",
                  rotated["precommits"]["round"] >= 1
                  and peers.ledger.state["governors"][governors[0]] == policy("governor-successor", 2))
            witness_archive = root / "witness-input.jsonl"
            archive.write_archive(witness_archive, genesis, [seal["native_block"] for seal in peers.seals])
            public, witnesses = history_renewal._fixture_policy(initial.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, backend)
            pin = history.policy_digest(public)
            now = int(time())
            statement = history.create_statement(witness_archive, public, pin, expected_tip=peers.ledger.tip,
                                                 issued_at=now, valid_until=now + 100, backend=backend)
            bundle = history.assemble([history._sign(name, material, statement, public, backend)
                                       for name, material in list(witnesses.items())[:public["witness_threshold"]]])
            trust = root / "witnessed"
            history_renewal.bootstrap(trust, witness_archive, public, pin, bundle, at_unix=now)
            pool = submission.TransactionPool(root / "pool", initial.chain_id)
            peer_relay = PeerRelay(genesis, initial.chain_id, ingress)
            for height in range(3, heights + 1):
                body = peers.ledger.transaction("transfer", "payer", {"to": "recipient", "amount": 3})
                signed = wallet.sign_message(backend, keys["payer"], ledger.tx_message(body))
                item = ledger.envelope(body, signed)
                if height == 3:
                    witnessed = submission.WitnessedView(witness_archive, trust).current()
                    receipt = pool.submit(item, witnessed)
                    offer = pool.drive_native(peer_relay.snapshot, peer_relay.offer, trust)
                    accepted = offer["peer_accepted"] and pool.receipt(receipt["id"])["state"] == "queued"
                else:
                    accepted = submit(ingress, item, standard=True)["accepted"]
                check(f"height {height} admits the signed envelope", accepted)
                certified = peers.collect(height, survivors)
                check(f"height {height} finalizes the exact admitted envelope",
                      certified["native_block"]["body"]["transactions"] == [item]
                      and offline not in certified["native_block"]["certificate"])
                if height == 3:
                    pool.drive_native(peer_relay.snapshot, peer_relay.offer, trust)
                    included = pool.receipt(receipt["id"])
                    check("gateway receipt advances only after verified native round evidence",
                          included["state"] == "certified" and included["included_block"] == peers.ledger.tip)
            terminal = peers.ledger
            peers.start((offline,))
            status = peers.status(offline, heights)
            check("restarted validator catches up to the exact signed head",
                  status["tip"] == terminal.tip and status["sources"].get(str(heights)) == "peer-sync")
            check("native progression requires no per-height coordinator plan",
                  not (root / "peers" / "plans").exists())
            for height, seal in enumerate(peers.seals, start=1):
                wallet.write_json(output / "seals" / f"{height:08d}.json", seal)
            archive_path = output / "ledger.jsonl"
            archive.write_archive(archive_path, genesis, [seal["native_block"] for seal in peers.seals])
            read = seal_reader(output / "seals")
            broken = deepcopy(read(1))
            broken["prevotes"]["round"] += 1
            tampered = NativeHistory(genesis, initial.chain_id, lambda index: broken if index == 1 else read(index))
            destination = root / "new-observer"
            try:
                restore(tampered, heights, terminal.tip, destination)
            except ValueError:
                check("altered round evidence leaves no published observer", not destination.exists())
            else:
                check("altered round evidence leaves no published observer", False)
            clean = NativeHistory(genesis, initial.chain_id, read)
            restore(clean, heights, terminal.tip, destination)
            observer = Store(destination, genesis, crypto=backend)
            try:
                check("fresh observer restores the same ledger with no signer identity",
                      observer.ledger.state == terminal.state and observer.ledger.tip == terminal.tip
                      and observer._pinned_validator is None)
            finally:
                observer.close()
            report = economics.report(archive_path, chain_id=initial.chain_id, start_tip=initial.chain_id,
                                      end_tip=terminal.tip)
            check("certified fee accounting agrees with operation count and preserves supply",
                  report["fees_base_units"]["total"] == str(5 + 2 * (heights - 2))
                  and sum(value["balance"] for value in terminal.state["accounts"].values()) == 5000)
    result = {
        "schema": "cryptogenesis.standard-native-qualification.v1", "validators": count,
        "transport": "TLS 1.3 with mutual authentication", "chain_id": initial.chain_id,
        "tip": terminal.tip, "height": heights, "native_transfer_blocks": heights - 2,
        "elapsed_ms": int((monotonic() - start) * 1000),
        "observed_rounds": [seal["precommits"]["round"] for seal in peers.seals],
        "checks": checks, "economics": report, "scope": "same-host processes, disposable credentials, valueless units",
    }
    wallet.write_json(output / "report.json", result)
    return result


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--validators", type=int, choices=(4, 7), required=True)
    parser.add_argument("--heights", type=int, choices=range(3, 33), default=14)
    parser.add_argument("--sustained", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        args.output.mkdir(mode=0o700, parents=True)
        print(canonical(run(args.output, args.validators, args.heights, sustained=args.sustained)).decode())
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
