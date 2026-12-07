"""Certify growing rosters over loopback mTLS and restore their public history."""

import argparse
from contextlib import closing
from itertools import combinations
import json
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from cryptogenesis import governance, ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.node import Store

from .live_admission import submit
from .live_admission_campaign import LiveNetwork
from .native_history import NativeHistory, restore, seal_reader
from .unified_network import StandardCrypto
from .unified_rules import StandardNativeLedger


def require(condition, message):
    if not condition:
        raise ledger.LedgerError(message)


def elapsed_ms(start):
    return round((monotonic() - start) * 1000)


def quorum_model(seats):
    threshold = (2 * seats) // 3 + 1
    faults = (seats - 1) // 3
    quorums = [sum(1 << seat for seat in group) for group in combinations(range(seats), threshold)]
    overlap = min((a & b).bit_count() for a, b in combinations(quorums, 2))
    require(overlap == 2 * threshold - seats > faults, "quorum overlap lacks an honest seat")
    require(seats - faults >= threshold, "honest seats cannot form a quorum")
    return {"seats": seats, "quorum": threshold, "fault_budget": faults, "minimum_overlap": overlap,
            "quorum_pairs_checked": len(quorums) * (len(quorums) - 1) // 2}


def inspect_seal(seal, parent, advanced, expected, started):
    body = seal["native_block"]["body"]
    require(body["transactions"] == [expected], "certificate changed the admitted transaction")
    require(body["epoch"] == parent.state["epoch"] and body["parent_hash"] == parent.tip,
            "certificate did not use its old roster parent and epoch")
    roster = set(parent.state["validators"])
    sections = (seal["prevotes"]["signatures"], seal["precommits"]["signatures"],
                seal["native_block"]["certificate"])
    require(all(len(votes) == parent.quorum and votes.keys() <= roster for votes in sections),
            "certificate changed its authorized signer set")
    values = advanced.state["accounts"]
    require(sum(record["balance"] for record in values.values()) == 1000, "native TEST supply changed")
    return {"height": advanced.height, "operation": expected["body"]["kind"],
            "seats_before": parent.validator_count, "seats_after": advanced.validator_count,
            "old_quorum": parent.quorum, "next_quorum": advanced.quorum,
            "epoch": advanced.state["epoch"], "round": seal["precommits"]["round"],
            "tip": advanced.tip, "seal_bytes": len(canonical(seal)),
            "block_body_bytes": len(canonical(body)), "ms_from_offer": elapsed_ms(started)}


def run(output, halt_seconds):
    backend = StandardCrypto()
    roles = tuple(f"validator-{n:02}" for n in range(1, 15))
    governors = tuple(f"governor-{n}" for n in range(1, 5))
    starting = roles[:7]
    keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
            for name in ("alice", "bob", *roles, *governors)}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    genesis = ledger.make_genesis(
        {name: {"balance": balance, "policy": policy(name)} for name, balance in (("alice", 1000), ("bob", 0))},
        {name: policy(name) for name in starting}, "SOVEREIGN valueless expandable validator qualification",
        pq_only=True, native_rounds=True, sustained_rounds=True, validator_replacement=True,
        native_asset={"symbol": "TEST", "decimals": 0}, governors={name: policy(name) for name in governors},
        validator_capacity=ledger.EXPANDABLE_VALIDATOR_PROFILE,
    )
    initial = StandardNativeLedger(genesis, backend)
    wallet.write_json(output / "genesis.json", genesis)
    timeline = []
    began = monotonic()
    with TemporaryDirectory(prefix="validation-roles-", dir=output.parent) as scratch:
        root = Path(scratch) / "peers"
        with LiveNetwork(root, initial, {name: keys[name] for name in roles}, tls=True) as peers:
            peers.start(roles)
            require(all(peers.status(role, 0)["active"] == (role in starting) for role in roles),
                    "transport enrollment did not preserve initial voting authority")
            require(len({process.pid for process in peers.members.values()}) == len(roles), "roles share a process")

            def payment(amount):
                body = peers.ledger.transaction("transfer", "alice", {"to": "bob", "amount": amount})
                return ledger.envelope(body, wallet.sign_message(backend, keys["alice"], ledger.tx_message(body)))

            def change(kind, incoming, **details):
                parent = peers.ledger
                request = governance.prepare_request(parent, kind, {"incoming": incoming, "policy": policy(incoming),
                                                                     **details}, valid_for=1)
                body = request["transaction"]
                approvals = {name: wallet.sign_message(backend, keys[name], ledger.tx_message(body))
                             for name in governors[:3]}
                proof = wallet.sign_message(backend, keys[incoming], ledger.proof_message(body))
                return ledger.envelope(body, proof=proof, approvals=approvals)

            def certify(intent, observed, *, already_offered=None):
                parent = peers.ledger
                started = monotonic() if already_offered is None else already_offered
                if already_offered is None:
                    require(submit(root / "validator-01", intent, standard=True)["accepted"],
                            "live native intake rejected a qualified intent")
                seal = peers.collect(parent.height + 1, observed)
                row = inspect_seal(seal, parent, peers.ledger, intent, started)
                wallet.write_json(output / "seals" / f"{peers.ledger.height:08d}.json", seal)
                timeline.append(row)
                print(json.dumps(row), flush=True)

            blocked = submit(root / roles[-1], payment(1), standard=True)
            require(not blocked["accepted"], "pre-enrolled transport identity obtained validator authority")
            certify(payment(1), roles)
            for incoming in roles[7:13]:
                old = peers.ledger
                certify(change("add_validator", incoming, parent=old.tip), roles)
                admitted = peers.ledger
                require(admitted.validator_count == old.validator_count + 1
                        and admitted.state["epoch"] == old.state["epoch"] + 1
                        and peers.status(incoming, admitted.height)["active"],
                        "joining peer did not activate from its authenticated transition")

            next_round_leaders = {roles[(peers.ledger.height + offset) % 13] for offset in (0, 1)}
            unavailable = tuple(role for role in reversed(roles[:13])
                                if role not in next_round_leaders and role != "validator-01")[:5]
            for role in unavailable[:4]:
                peers.stop(role)
            available = tuple(role for role in roles if role not in unavailable[:4])
            certify(payment(2), available)

            peers.stop(unavailable[4])
            pending = payment(3)
            before = peers.ledger.height
            watched = tuple(role for role in available if role != unavailable[4])
            started = monotonic()
            require(submit(root / "validator-01", pending, standard=True)["accepted"],
                    "authenticated intake did not retain the queued payment")
            halt_start = monotonic()
            while monotonic() - halt_start < halt_seconds:
                require(all(peers.status(role, before)["height"] == before for role in watched),
                        "native chain advanced below quorum")
                sleep(0.15)
            stalled = elapsed_ms(halt_start)
            peers.start((unavailable[4],))
            peers.status(unavailable[4], before)
            certify(pending, available, already_offered=started)
            peers.start(unavailable[:4])
            tip = peers.ledger.tip
            require(all(peers.status(role, peers.ledger.height)["tip"] == tip for role in roles),
                    "restarted peers did not recover the exact certified head")

            outgoing = roles[12]
            certify(change("replace_validator", roles[13], outgoing=outgoing), roles)
            final_roles = tuple(role for role in roles if role != outgoing)
            require(not peers.status(outgoing, peers.ledger.height)["active"], "outgoing seat retained voting authority")
            certify(payment(4), final_roles)
            require(peers.status(outgoing, peers.ledger.height - 1)["height"] == peers.ledger.height - 1,
                    "retired peer did not preserve its last certified history")
            terminal = peers.ledger

    pin = {"chain_id": initial.chain_id, "height": terminal.height,
           "tip": terminal.tip, "state_root": terminal.state_commitment()}
    wallet.write_json(output / "checkpoint.json", pin)
    result = {"schema": "sov.validation-transcendence-roster.v1", "verdict": "PASS",
              "source": check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
              "scope": "valueless loopback mTLS; one host; one administrator; disposable credentials",
              "checkpoint": pin, "blocks": timeline, "active_seats": terminal.validator_count,
              "staged_processes": len(roles), "under_quorum_ms": stalled,
              "continued_with_four_unavailable": True, "resumed_same_queued_transaction": True,
              "replaced_and_retired_one_seat": True, "alice": terminal.state["accounts"]["alice"]["balance"],
              "bob": terminal.state["accounts"]["bob"]["balance"], "wall_ms": elapsed_ms(began),
              "quorum_model": [quorum_model(n) for n in range(7, 14)]}
    wallet.write_json(output / "report.json", result)


def replay(output, pin, destination):
    genesis = wallet.read_json(output / "genesis.json")
    started = monotonic()
    with closing(NativeHistory(genesis, pin["chain_id"], seal_reader(output / "seals"))) as history:
        restore(history, pin["height"], pin["tip"], destination)
    with closing(Store(destination, genesis)) as observer:
        chain = observer.ledger
        require(chain.state_commitment() == pin["state_root"] and observer._pinned_validator is None,
                "keyless restored state differs from the independently supplied checkpoint")
        require(chain.validator_count == 13 and chain.state["accounts"]["bob"]["balance"] == 10,
                "restored membership or settlement differs from the registered workload")
        result = {"verdict": "PASS", "checkpoint": pin, "seats": chain.validator_count,
                  "keyless": True, "elapsed_ms": elapsed_ms(started)}
    print(json.dumps(result, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    producer = commands.add_parser("run")
    producer.add_argument("output", type=Path)
    producer.add_argument("--halt-seconds", type=int, choices=range(1, 121), default=6)
    reader = commands.add_parser("replay")
    reader.add_argument("output", type=Path)
    reader.add_argument("--trusted-checkpoint", type=Path, required=True)
    reader.add_argument("--restore", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "run":
        args.output.mkdir(mode=0o700)
        run(args.output, args.halt_seconds)
    else:
        replay(args.output, wallet.read_json(args.trusted_checkpoint), args.restore)


if __name__ == "__main__":
    main()
