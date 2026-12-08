"""Run and replay the expanded dual-PQ TEST roster on disposable loopback mTLS peers."""

import argparse
from contextlib import closing
import json
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from cryptogenesis import governance, ledger, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.node import Store

from .distributed_peer import leader
from .live_admission import submit
from .live_admission_campaign import LiveNetwork
from .native_history import NativeHistory, restore, seal_reader
from .unified_network import StandardCrypto
from .unified_rules import StandardNativeLedger
from .validation_transcendence import elapsed_ms, require


SUPPLY = 1_000


def verify_block(seal, previous, current, intent):
    body = seal["native_block"]["body"]
    roster = previous._state["validators"].keys()
    require(body["transactions"] == [intent] and body["epoch"] == previous._state["epoch"]
            and body["parent_hash"] == previous.tip, "unexpected certified transaction or parent")
    groups = (seal["prevotes"]["signatures"], seal["precommits"]["signatures"], seal["native_block"]["certificate"])
    require(all(len(group) == previous.quorum and group.keys() <= roster
                and all(signatures.keys() == set(ledger.PQ_ONLY_ALGORITHMS) for signatures in group.values())
                for group in groups), "certificate differs from the outgoing dual-PQ quorum")
    balances = {name: account["balance"] for name, account in current._state["accounts"].items()}
    require(sum(balances.values()) == SUPPLY, "TEST supply changed")
    return balances


def checkpoint(chain):
    return {"chain_id": chain.chain_id, "height": chain.height, "tip": chain.tip,
            "state_root": chain.state_commitment()}


def source_identity():
    source = check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    tree = check_output(["git", "rev-parse", f"{source}^{{tree}}"], text=True).strip()
    require(not check_output(["git", "status", "--porcelain", "--untracked-files=no"], text=True),
            "the live consensus campaign requires a clean tracked checkout")
    return source, tree


def run(output, halt_seconds, *, network_factory=LiveNetwork):
    source, tree = source_identity()
    crypto = StandardCrypto()
    roles = tuple(f"validator-{i:02}" for i in range(1, ledger.EXPANDED_TEST_LIMIT + 1))
    governors = tuple(f"governor-{i}" for i in range(1, 5))
    accounts = ("alice", "bob")
    incoming = roles[-1]
    initial_roster = roles[:-1]
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for name in (*accounts, *roles, *governors)}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    genesis = ledger.make_genesis(
        {name: {"balance": balance, "policy": policy(name)} for name, balance in zip(accounts, (SUPPLY, 0), strict=True)},
        {name: policy(name) for name in initial_roster}, "SOVEREIGN 25-seat consensus TEST ramp",
        pq_only=True, native_rounds=True, sustained_rounds=True, validator_replacement=True,
        governors={name: policy(name) for name in governors}, native_asset={"symbol": "TEST", "decimals": 0},
        validator_capacity=ledger.EXPANDED_TEST_PROFILE,
    )
    initial = StandardNativeLedger(genesis, crypto)
    wallet.write_json(output / "genesis.json", genesis)
    blocks = []
    started = monotonic()
    with TemporaryDirectory(prefix="consensus-peers-", dir=output.parent) as scratch:
        root = Path(scratch)
        with network_factory(root, initial, {role: keys[role] for role in roles}, tls=True) as network:
            network.start(roles)
            require(len({process.pid for process in network.members.values()}) == len(roles)
                    and not network.status(incoming, 0)["active"], "staged identity unexpectedly holds a voting seat")

            def transfer(amount):
                body = network.ledger.transaction("transfer", "alice", {"to": "bob", "amount": amount})
                return ledger.envelope(body, wallet.sign_message(crypto, keys["alice"], ledger.tx_message(body)))

            def motion(kind, payload, *, entrant=None):
                parent = network.ledger
                request = governance.prepare_request(parent, kind, {"parent": parent.tip, **payload}, valid_for=1)
                body = request["transaction"]
                approvals = {name: wallet.sign_message(crypto, keys[name], ledger.tx_message(body))
                             for name in governors[:3]}
                proof = wallet.sign_message(crypto, keys[entrant], ledger.proof_message(body)) if entrant else {}
                return ledger.envelope(body, approvals=approvals, proof=proof)

            def offer(intent):
                begin = monotonic()
                require(submit(root / roles[0], intent, standard=True)["accepted"], "signed intent was refused")
                return begin

            def certify(intent, expected, *, offered=None):
                previous = network.ledger
                begin = offer(intent) if offered is None else offered
                seal = network.collect(previous.height + 1, expected)
                current = network.ledger
                balances = verify_block(seal, previous, current, intent)
                size = len(canonical(seal, max_bytes=previous.round_envelope_budget))
                row = {"height": current.height, "intent": intent["body"]["kind"],
                       "seats_before": previous.validator_count, "seats_after": current.validator_count,
                       "quorum": previous.quorum, "round": seal["precommits"]["round"],
                       "epoch": current._state["epoch"], "seal_bytes": size,
                       "offer_to_all_observed_ms": elapsed_ms(begin), "observed_peers": len(expected),
                       "tip": current.tip, "balances": balances}
                wallet.write_json(output / "seals" / f"{current.height:08}.json", seal,
                                  max_bytes=previous.round_envelope_budget)
                blocks.append(row)
                print(json.dumps(row), flush=True)
                return seal

            certify(motion("add_validator", {"incoming": incoming, "policy": policy(incoming)}, entrant=incoming), roles)
            require(network.status(incoming, 1)["active"] and network.ledger.validator_count == 25,
                    "the authenticated entrant was not activated")
            intent = transfer(2)
            height = network.ledger.height + 1
            first = leader(roles, 0, height)
            second = leader(roles, 1, height)
            excluded = {roles[0], second, incoming}
            unavailable = [first, *[name for name in reversed(roles) if name not in excluded | {first}][:7]]
            require(first not in excluded and len(set(unavailable)) == 8, "invalid scheduled leader-loss experiment")
            for name in unavailable:
                network.stop(name)
            available = tuple(name for name in roles if name not in unavailable)
            seal = certify(intent, available)
            require(seal["precommits"]["round"] >= 1 and incoming in seal["native_block"]["certificate"],
                    "the replacement round or entrant's native vote was not observed")

            next_leader = leader(roles, 0, network.ledger.height + 1)
            stopped = next(name for name in reversed(available) if name not in (roles[0], incoming, next_leader))
            network.stop(stopped)
            under_quorum = tuple(name for name in available if name != stopped)
            pending = transfer(3)
            offered = offer(pending)
            held_at = network.ledger.height
            halt_start = monotonic()
            while monotonic() - halt_start < halt_seconds:
                require(all(network.status(name, held_at)["height"] == held_at for name in under_quorum),
                        "a live peer advanced below quorum")
                sleep(0.15)
            halt_ms = elapsed_ms(halt_start)
            network.start((stopped,))
            certify(pending, available, offered=offered)
            network.start(unavailable)
            require(all(network.status(name, 3)["tip"] == network.ledger.tip for name in roles),
                    "restarted peers did not recover the same certified tip")
            certify(motion("retire_validator", {"outgoing": incoming}), roles)
            require(not network.status(incoming, 4)["active"], "retired validator still claims active authority")
            certify(transfer(5), initial_roster)
            require(network.status(incoming, 4)["height"] == 4, "retired peer advanced as an active role")
            terminal = network.ledger

    pin = checkpoint(terminal)
    wallet.write_json(output / "checkpoint.json", pin)
    require(source_identity() == (source, tree), "the live consensus checkout changed during execution")
    wallet.write_json(output / "report.json", {
        "source": source, "tree": tree,
        "scope": "isolated loopback mTLS; one administered host; disposable TEST keys",
        "processes": len(roles), "initial_seats": len(initial_roster), "max_active_seats": 25,
        "below_quorum_peers": len(under_quorum), "below_quorum_duration_ms": halt_ms,
        "blocks": blocks, "checkpoint": pin, "wall_ms": elapsed_ms(started),
    })


def replay(output, pin, destination):
    genesis = wallet.read_json(output / "genesis.json")
    budget = StandardNativeLedger(genesis).round_envelope_budget
    with closing(NativeHistory(genesis, pin["chain_id"], seal_reader(output / "seals", max_bytes=budget),
                               retain_blocks=False)) as history:
        restore(history, pin["height"], pin["tip"], destination)
    with closing(Store(destination, genesis)) as observer:
        chain = observer.ledger
        balances = {name: account["balance"] for name, account in chain._state["accounts"].items()}
        require(checkpoint(chain) == pin and chain.validator_count == 24 and observer._pinned_validator is None
                and balances == {"alice": 990, "bob": 10},
                "keyless restore differs from the expected roster, history or settled balances")
    print(json.dumps({"keyless": True, "checkpoint": pin, "balances": balances, "seats": 24}, sort_keys=True))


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
