"""Observe three ordinary native transfers and an intentional one-peer outage."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from qualification.distributed_peer import leader
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger

from stress_probe import Recorder, bounded_read, plan_bytes, verify

SOURCE = "598302b4f7b965f8a4efb46e7ffeb2928da7e932"
CONTRACT = {
    "schema": "sovereign.valueless-stress-observer.v1", "source": SOURCE,
    "min_duration_ns": 1_000_000_000, "max_sample_gap_ns": 45_000_000_000,
    "max_finality_gap_ns": 45_000_000_000, "min_finalized": 3, "max_degraded_samples": 1,
}
ROSTER = tuple(f"validator-{i}" for i in range(1, 5))
GOVERNORS = tuple(f"governor-{i}" for i in range(1, 5))


def run(directory):
    backend = StandardCrypto()
    keys = {actor: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
            for actor in ("payer", "recipient", *ROSTER, *GOVERNORS)}
    policies = {name: ledger.make_policy(material.values()) for name, material in keys.items()}
    genesis = ledger.make_genesis(
        {name: {"balance": amount, "policy": policies[name]}
         for name, amount in (("payer", 100), ("recipient", 0))},
        {name: policies[name] for name in ROSTER}, "SOVEREIGN valueless stress instrument",
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={name: policies[name] for name in GOVERNORS},
    )
    chain = StandardNativeLedger(genesis, backend)
    plan = {**CONTRACT, "chain_id": chain.chain_id}
    plan_digest = sha256(plan_bytes(plan)).hexdigest()
    print(canonical({"pre_registered_plan": plan, "sha256": plan_digest}).decode(), flush=True)
    recorder = Recorder(directory, genesis, plan)
    with TemporaryDirectory(prefix="shadow-stress-") as work:
        with LiveNetwork(Path(work) / "peers", chain, {name: keys[name] for name in ROSTER}, tls=True) as peers:
            peers.start(ROSTER)
            offline = leader(ROSTER, 0, 2)
            checks = []
            for height in range(1, 4):
                if height == 2:
                    old_pid = peers.stop(offline)
                active = tuple(name for name in ROSTER if name != offline or height != 2)
                body = peers.ledger.transaction("transfer", "payer", {"to": "recipient", "amount": 3})
                packet = ledger.envelope(body, wallet.sign_message(backend, keys["payer"], ledger.tx_message(body)))
                if not submit(peers.root / active[-1], packet, standard=True)["accepted"]:
                    raise ledger.LedgerError("registered signed transfer refused")
                seal = peers.collect(height, active)
                if seal["native_block"]["body"]["transactions"] != [packet]:
                    raise ledger.LedgerError("native block differs from the registered transfer")
                current = recorder.sample(peers.fetch)
                if current["finalized_height"] != height or current["tip"] != peers.ledger.tip:
                    raise ledger.LedgerError("observer did not record the exact live finalized state")
                checks.append({"height": height, "round": seal["precommits"]["round"], "active_peers": len(active)})
                print(canonical({"live": checks[-1], **current}).decode(), flush=True)
                if height == 2:
                    if seal["precommits"]["round"] < 1 or offline in seal["native_block"]["certificate"]:
                        raise ledger.LedgerError("outage did not cause the required leader change")
                    peers.start((offline,))
                    recovered = peers.status(offline, height)
                    if recovered["pid"] == old_pid or recovered["tip"] != current["tip"]:
                        raise ledger.LedgerError("restarted peer did not converge on the authenticated head")
            final = recorder.observer.ledger.state["accounts"]
            if final["payer"]["balance"] != 91 or final["recipient"]["balance"] != 9:
                raise ledger.LedgerError("native transfer or supply reconciliation failed")
            # Keep one explicitly recorded no-progress sample after the last transfer.
            sleep(1.1)
            recorder.sample(peers.fetch)
    journal_digest = sha256(bounded_read(directory / "observations.jsonl", 64 * 1024)).hexdigest()
    result = verify(directory, plan_digest, journal_digest)
    print(canonical({"plan_sha256": plan_digest, "journal_sha256": journal_digest, "result": result,
                     "fixture_balance": {"payer": 91, "recipient": 9, "total": 100},
                     "restarted_peer": offline, "native_workload": checks}).decode(), flush=True)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    raise SystemExit(run(parser.parse_args().directory))
