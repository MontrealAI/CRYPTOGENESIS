"""Qualify successive certified heights with validator replacement, rotation and peer catch-up."""

from argparse import ArgumentParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time

from cryptogenesis.archive import verify_archive, write_archive
from cryptogenesis.codec import canonical
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import (
    Ledger, LedgerError, PQ_ONLY_ALGORITHMS, _object, envelope, make_genesis, make_policy, proof_message, tx_message,
)
from cryptogenesis.wallet import new_keys, read_json, save_wallet, sign_message, write_json
from qualification.chained_peer import FINAL_HEIGHT, ROTATING, SOAK_HEIGHT, run_chained_peer, verify_seal
from qualification.distributed_peer import check_packet, get_peer_value, signed_message
from qualification.distributed_round import _Cohort
from qualification.round_transcript import _Rules


ENTRANT = "incoming"


def fixture(size, crypto, *, soak=False):
    roster = tuple(f"validator-{index}" for index in range(1, size + 1))
    outgoing = roster[-1]
    keys = {name: new_keys(crypto, PQ_ONLY_ALGORITHMS) for name in ("alice", "bob", *roster, ENTRANT)}
    rotated = new_keys(crypto, PQ_ONLY_ALGORITHMS)
    genesis = make_genesis(
        {actor: {"balance": balance, "policy": make_policy(keys[actor].values())}
         for actor, balance in (("alice", 100), ("bob", 0))},
        {actor: make_policy(keys[actor].values()) for actor in roster},
        pq_only=True, validator_replacement=True,
    )
    base = Ledger(genesis, crypto=crypto)
    initial = (*roster[1:base.quorum], outgoing)
    successor = (ENTRANT, *initial[:-1])

    def transfer(amount, nonce):
        body = base.transaction("transfer", "alice", {"to": "bob", "amount": amount})
        body["nonce"] = nonce
        return envelope(body, sign_message(crypto, keys["alice"], tx_message(body)))

    def change(operation, payload, proof_keys, approvers, index):
        body = base.transaction(operation, "governance", payload)
        body["nonce"], body["policy_version"] = index, index
        approvals = {identity: sign_message(crypto, keys[identity], tx_message(body)) for identity in approvers}
        return envelope(body, proof=sign_message(crypto, proof_keys, proof_message(body)), approvals=approvals)

    replace = change("replace_validator", {"outgoing": outgoing, "incoming": ENTRANT,
                                           "policy": make_policy(keys[ENTRANT].values())}, keys[ENTRANT], initial, 0)
    rotate = change("rotate_validator", {"validator": ROTATING, "policy": make_policy(rotated.values(), version=2)},
                    rotated, successor, 1)
    # These independently signed fixture intents are inputs. The peers derive
    # proposals from certified state and no finality signatures are staged.
    schedule = [transfer(7, 0), replace, rotate, transfer(10, 1)]
    if soak:
        schedule.extend(transfer(1, nonce) for nonce in range(2, 2 + SOAK_HEIGHT - FINAL_HEIGHT))
    wallets = {name: keys[name] for name in (*roster, ENTRANT)}
    return genesis, schedule, wallets, rotated, initial, successor


def verify_rotation_halt(ledger, body, control):
    _object(control, {"anchor", "timeouts"}, "post-rotation subquorum")
    rules = _Rules.from_certified_parent(ledger, [body])
    timeouts = control["timeouts"]
    if (canonical(control["anchor"]) != canonical(rules.anchor)
            or type(timeouts) is not list or len(timeouts) != ledger.quorum - 1):
        raise LedgerError("post-rotation evidence must contain exactly a subquorum of timeouts")
    for packet in timeouts:
        check_packet(rules, packet)
        if packet["kind"] != "timeout" or packet["round"] != 0:
            raise LedgerError("post-rotation timeouts belong to the wrong phase or round")
    signers = {packet["validator"] for packet in timeouts}
    if ROTATING in signers or len(signers) != ledger.quorum - 1:
        raise LedgerError("post-rotation timeouts do not come from the remaining distinct validators")
    return sorted(signers)


def verify_key_change(ledger, seal, former_policy):
    rules = _Rules.from_certified_parent(ledger, [seal["native_block"]["body"]])
    precommits = seal["precommits"]
    signatures = precommits["signatures"][ROTATING]
    packet = {"kind": "precommit", "validator": ROTATING, "round": precommits["round"],
              "proposal": precommits["proposal"], "signatures": signatures}
    check_packet(rules, packet)
    message = signed_message(rules, packet)
    for algorithm, signature in signatures.items():
        if ledger.crypto.verify(algorithm, former_policy["keys"][algorithm], signature, message):
            raise LedgerError("an obsolete public key validates the post-rotation precommit")


def verify_case(directory, *, expected_chain_id=None, expected_tip=None, soak=False):
    """Replay the incoming and outgoing epochs from public evidence only."""
    genesis = read_json(directory / "genesis.json")
    ledger = Ledger(genesis)
    if expected_chain_id is not None and expected_chain_id != ledger.chain_id:
        raise LedgerError("chained evidence does not match the trusted genesis")
    old = ledger.state["validators"]
    outgoing = max(old)
    followups = SOAK_HEIGHT - FINAL_HEIGHT if soak else 0
    credits = (7, 0, 0, 10) + (1,) * followups
    operations = ("transfer", "replace_validator", "rotate_validator", "transfer") + ("transfer",) * followups
    epochs = (0, 0, 1, 2) + (2,) * followups
    events, blocks = [], []
    for height, (kind, amount, epoch) in enumerate(zip(operations, credits, epochs, strict=True), start=1):
        seal = read_json(directory / f"height-{height}.json")
        before = ledger
        prestate = before.state
        ledger = verify_seal(before, seal)
        block = seal["native_block"]
        if (ledger.height != height or seal["anchor"]["epoch"] != epoch or len(block["body"]["transactions"]) != 1
                or height == 1 and seal["precommits"]["round"] != 1):
            raise LedgerError("certified height, round or epoch differs from the qualification sequence")
        tx = block["body"]["transactions"][0]["body"]
        if tx["kind"] != kind:
            raise LedgerError("the archived transaction differs from the qualified operation")
        native_signers = set(block["certificate"])
        for proof in (seal["prevotes"], seal["precommits"]):
            if set(proof["signatures"]) != native_signers:
                raise LedgerError("the bounded fixture requires the same reachable signers in each phase")
        poststate = ledger.state
        if kind == "transfer":
            if tx["actor"] != "alice" or tx["payload"] != {"to": "bob", "amount": amount}:
                raise LedgerError("the archived transfer differs from the qualification fixture")
        if kind == "replace_validator":
            if (tx["payload"]["outgoing"] != outgoing or tx["payload"]["incoming"] != ENTRANT
                    or set(poststate["validators"]) != (set(old) - {outgoing}) | {ENTRANT}
                    or poststate["retired_validators"] != [outgoing] or poststate["epoch"] != 1):
                raise LedgerError("the certified replacement did not change one authorized seat")
        if kind == "rotate_validator":
            previous, current = prestate["validators"][ROTATING], poststate["validators"][ROTATING]
            if (tx["payload"]["validator"] != ROTATING or current["version"] != previous["version"] + 1
                    or current["keys"] == previous["keys"] or poststate["epoch"] != 2):
                raise LedgerError("the certified rotation did not install its new policy")
        if height >= 3 and (ENTRANT not in native_signers or outgoing in native_signers or ROTATING not in native_signers):
            raise LedgerError("post-handover certificates lack the active entrant and rotated identity")
        if height == FINAL_HEIGHT:
            halted = verify_rotation_halt(before, block["body"], read_json(directory / "rotation-halt.json"))
            verify_key_change(before, seal, old[ROTATING])
        events.append({"height": height, "kind": kind, "round": seal["precommits"]["round"],
                       "pre_epoch": seal["anchor"]["epoch"], "post_epoch": poststate["epoch"],
                       "validator_policy_versions": {name: policy["version"]
                                                     for name, policy in prestate["validators"].items()},
                       "native_signers": sorted(native_signers)})
        blocks.append(block)
    if expected_tip is not None and expected_tip != ledger.tip:
        raise LedgerError("chained evidence does not match the trusted tip")
    archived = []

    def compare(_state, block):
        if block is not None:
            archived.append(block)

    independent = verify_archive(directory / "ledger.jsonl", expected_chain_id=ledger.chain_id,
                                 expected_tip=ledger.tip, observe_state=compare)
    balances = {actor: item["balance"] for actor, item in independent.state["accounts"].items()}
    if archived != blocks or independent.state != ledger.state or balances != {"alice": 83 - followups, "bob": 17 + followups}:
        raise LedgerError("native archive and chained round replay disagree")
    return {"passed": True, "validators": ledger.validator_count, "quorum": ledger.quorum,
            "height": ledger.height, "chain_id": ledger.chain_id, "tip": ledger.tip,
            "balances": balances, "events": events, "rotation_subquorum_signers": halted,
            "current_precommit_rejected_by_replaced_public_keys": list(PQ_ONLY_ALGORITHMS)}


def status(cohort, role, height):
    def observed():
        path = cohort.root / role / "status.json"
        if not path.exists():
            return None
        value = read_json(path)
        pid = cohort.members[role][0].pid
        return value if value["pid"] == pid and value["height"] >= height else None

    return cohort.wait(observed, f"{role} certified at height {height}")


def collect(cohort, peer, height):
    return cohort.wait(lambda: get_peer_value(cohort.endpoints[peer], f"/certified/{height}"),
                       f"peer certificate at height {height}")


def observe_halt(cohort, genesis, backend, successor, body, prefix):
    ledger = Ledger(genesis, crypto=backend)
    for seal in prefix:
        ledger = verify_seal(ledger, seal)
    proposed = ledger.prepare_block([body])
    rules = _Rules.from_certified_parent(ledger, [proposed])
    remaining = [name for name in successor if name != ROTATING]

    def observe_timeouts():
        packets = []
        for name in remaining:
            for packet in cohort.packets(name):
                if packet["kind"] != "timeout" or packet["round"] != 0 or packet["validator"] != name:
                    continue
                try:
                    check_packet(rules, packet)
                except ValueError:
                    continue
                packets.append(packet)
                break
        if len(packets) == len(remaining):
            return packets

    control = {"anchor": rules.anchor,
               "timeouts": cohort.wait(observe_timeouts, "authenticated post-rotation subquorum")}
    verify_rotation_halt(ledger, proposed, control)
    for name in remaining:
        if get_peer_value(cohort.endpoints[name], f"/certified/{FINAL_HEIGHT}") is not None:
            raise LedgerError("the remaining subquorum certified a block during the outage")
    return control


def exercise(size, output, *, soak=False):
    backend = OpenSSLCrypto()
    genesis, schedule, wallets, rotated, initial, successor = fixture(size, backend, soak=soak)
    terminal = len(schedule)
    followups = terminal - FINAL_HEIGHT
    expected_balances = {"alice": 83 - followups, "bob": 17 + followups}
    roster = tuple(genesis["validators"])
    outgoing = roster[-1]
    late = tuple(name for name in roster if name not in initial)
    started = time.monotonic()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="cryptogenesis-chained-round-") as tmp:
        root = Path(tmp)
        with _Cohort(root, genesis, schedule, wallets, "chained", runner=run_chained_peer) as cohort:
            save_wallet(root / ROTATING / "wallet.v2.json", rotated)
            cohort.start(initial)
            cohort.start_rounds.value = 1
            retired = status(cohort, outgoing, 2)
            if retired["active"] or retired["store_height"] != 2 or retired["epoch"] != 1:
                raise LedgerError("outgoing validator did not durably halt at the replacement")

            cohort.start((ENTRANT,))
            entrant = status(cohort, ENTRANT, 2)
            if (entrant["initial_height"] != 0 or not entrant["active"]
                    or entrant["sources"].get("1") != "peer-sync" or entrant["sources"].get("2") != "peer-sync"):
                raise LedgerError("entrant did not install both certified heights before joining")

            before = status(cohort, ROTATING, 3)
            prefix = [collect(cohort, ROTATING, height) for height in range(1, FINAL_HEIGHT)]
            prior_pid = cohort.stop_role(ROTATING)
            halt = observe_halt(cohort, genesis, backend, successor, schedule[FINAL_HEIGHT - 1], prefix)
            cohort.start((ROTATING,))
            fresh_pid = cohort.members[ROTATING][0].pid
            after = status(cohort, ROTATING, 3)
            if (prior_pid != before["pid"] or fresh_pid != after["pid"] or fresh_pid == prior_pid
                    or after["initial_height"] != 3 or after["store_height"] < 3 or after["epoch"] != 2
                    or (after["height"] == 3 and after["tip"] != before["tip"])):
                raise LedgerError("the restarted signer did not reopen its certified rotation")
            for height in range(FINAL_HEIGHT, terminal):
                status(cohort, ROTATING, height)
            for identity in successor:
                status(cohort, identity, terminal)
            tip_peer = status(cohort, ROTATING, terminal)
            cohort.start(late)
            for height in range(FINAL_HEIGHT, terminal):
                for identity in late:
                    status(cohort, identity, height)
            receipts = {identity: status(cohort, identity, terminal) for identity in (*successor, *late)}
            if any(item["tip"] != tip_peer["tip"] or item["store_height"] != terminal
                   or item["balances"] != expected_balances for item in receipts.values()):
                raise LedgerError("certified continuing peers did not converge")
            if any(item["initial_height"] != 0 or len(item["sources"]) != terminal
                   or set(item["sources"].values()) != {"peer-sync"} for item in (receipts[name] for name in late)):
                raise LedgerError("late incumbents did not install the entire certified chain from peers")
            if (status(cohort, outgoing, 2) != retired
                    or get_peer_value(cohort.endpoints[outgoing], "/certified/3") is not None):
                raise LedgerError("the retired signer did not retain its last active height")

            seals = [collect(cohort, ROTATING, height) for height in range(1, terminal + 1)]
            for height in range(1, terminal + 1):
                if all(item["sources"].get(str(height)) != "local-quorum"
                       for item in (*receipts.values(), retired)):
                    raise LedgerError(f"height {height} lacks a locally formed peer quorum")
            write_json(output / "genesis.json", genesis)
            write_json(output / "rotation-halt.json", halt)
            for height, seal in enumerate(seals, start=1):
                write_json(output / f"height-{height}.json", seal)
            write_archive(output / "ledger.jsonl", genesis, [seal["native_block"] for seal in seals])
    report = verify_case(output, expected_tip=tip_peer["tip"], soak=soak)
    duration = "twelve heights" if soak else "four heights"
    report.update({"scope": f"{duration}, preauthorized intents, one host and bounded peer faults",
                   "openssl": backend.version, "elapsed_milliseconds": round((time.monotonic() - started) * 1000),
                   "retired": retired, "restart": {"before": before, "after": after},
                   "process_receipts": receipts})
    write_json(output / "report.json", report)
    return report


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--output", type=Path)
    modes.add_argument("--verify", type=Path)
    parser.add_argument("--validators", type=int, choices=(4, 7), action="append")
    parser.add_argument("--soak", action="store_true", help="run or verify the optional twelve-height schedule")
    parser.add_argument("--chain-id")
    parser.add_argument("--tip")
    args = parser.parse_args(argv)
    if args.verify:
        result = verify_case(args.verify, expected_chain_id=args.chain_id, expected_tip=args.tip, soak=args.soak)
    else:
        if args.chain_id is not None or args.tip is not None:
            parser.error("supply replay pins only with --verify")
        args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
        result = [exercise(size, args.output / str(size), soak=args.soak) for size in (args.validators or (4, 7))]
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
