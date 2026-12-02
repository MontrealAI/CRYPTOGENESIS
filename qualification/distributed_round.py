"""Qualify peer-driven dual-PQ round handover on four or seven local processes."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
import json
import multiprocessing
from pathlib import Path
import socket
import sqlite3
from tempfile import TemporaryDirectory
import time

from cryptogenesis.archive import verify_archive, write_archive
from cryptogenesis.codec import digest
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger, LedgerError, _object
from cryptogenesis.node import NodeError, Store
from cryptogenesis.wallet import read_json, save_wallet, write_json
from qualification.distributed_peer import check_packet, pull, run_peer
from qualification.round_transcript import _Rules, _Signer, _fixture


FORMAT = "cryptogenesis.distributed-round-evidence.v1"
SCENARIOS = ("proposer-loss", "split-lock")


def _proof(packets, phase, number, proposal, quorum):
    signatures = {packet["validator"]: packet["signatures"] for packet in packets
                  if packet["kind"] == phase and packet["round"] == number and packet["proposal"] == proposal}
    if len(signatures) < quorum:
        raise LedgerError("the peer observation lacks its prevote quorum")
    return {"phase": phase, "round": number, "proposal": proposal, "signatures": signatures}


def verify_bundle(bundle, crypto=None):
    """Verify the published signed statements and replay the native block."""
    _object(bundle, {"format", "scenario", "genesis", "proposals", "round_finality",
                     "native_block", "timeout_proofs", "locked_rounds", "leader_proposals"},
            "distributed qualification")
    if bundle["format"] != FORMAT or bundle["scenario"] not in SCENARIOS:
        raise LedgerError("unsupported distributed qualification bundle")
    backend = crypto if crypto is not None else OpenSSLCrypto()
    genesis = bundle["genesis"]
    ledger = Ledger(genesis, crypto=backend)
    rules = _Rules(genesis, bundle["proposals"], backend, validator_count=ledger.validator_count)
    roster = tuple(sorted(rules.state["validators"]))
    proof = bundle["round_finality"]
    rules.verify(proof)
    expected = 1 if bundle["scenario"] == "proposer-loss" else 2
    if (proof["phase"] != "precommit" or proof["proposal"] != rules.proposals[1] or proof["round"] != expected
            or type(bundle["timeout_proofs"]) is not list or len(bundle["timeout_proofs"]) != expected):
        raise LedgerError("the certified round does not match the selected scenario")
    for number, timeouts in enumerate(bundle["timeout_proofs"]):
        if type(timeouts) is not list or len(timeouts) != ledger.quorum:
            raise LedgerError("the public bundle lacks a timeout quorum")
        for timeout in timeouts:
            check_packet(rules, timeout)
            if timeout["kind"] != "timeout" or timeout["round"] != number:
                raise LedgerError("a timeout proof contains a different round or phase")
        if len({item["validator"] for item in timeouts}) != ledger.quorum:
            raise LedgerError("timeout identities must be distinct")
    proposals = bundle["leader_proposals"]
    sequence = ((1, rules.proposals[1], -1),) if expected == 1 else (
        (0, rules.proposals[0], -1), (1, rules.proposals[1], -1), (2, rules.proposals[1], 1),
    )
    if type(proposals) is not list or len(proposals) != len(sequence):
        raise LedgerError("the public bundle lacks the exact proposer sequence")
    for proposal, (number, commitment, prior) in zip(proposals, sequence, strict=True):
        check_packet(rules, proposal)
        if (proposal["kind"], proposal["round"], proposal["proposal"], proposal["prior"]) != (
                "proposal", number, commitment, prior
        ):
            raise LedgerError("the authenticated proposal differs from the expected handover")
    locked_rounds = bundle["locked_rounds"]
    if type(locked_rounds) is not list or len(locked_rounds) != (2 if expected == 2 else 0):
        raise LedgerError("the public bundle does not match the required lock observations")
    for number, lock in enumerate(locked_rounds):
        _object(lock, {"vote", "prevotes"}, "lock observation")
        vote, prevotes = lock["vote"], lock["prevotes"]
        check_packet(rules, vote)
        rules.verify(prevotes)
        expected_proposal = rules.proposals[number]
        if (vote["kind"], vote["round"], vote["proposal"], vote["validator"]) != (
                "precommit", number, expected_proposal, roster[number]
        ) or (prevotes["phase"], prevotes["round"], prevotes["proposal"]) != (
                "prevote", number, expected_proposal
        ):
            raise LedgerError("the observed lock does not match its prior quorum")
    ledger.commit(bundle["native_block"])
    balances = {role: entry["balance"] for role, entry in ledger.state["accounts"].items()}
    if ledger.tip != proof["proposal"] or balances != {"alice": 977, "bob": 23}:
        raise LedgerError("native ledger replay differs from the round decision")
    return {"scenario": bundle["scenario"], "validators": ledger.validator_count, "threshold": ledger.quorum,
            "finality_round": proof["round"], "tip": ledger.tip, "balances": balances,
            "transcript": digest("distributed-round-evidence-v1", bundle), "passed": True}


def _fixed_lock_control(crypto, genesis, proposals, wallets, root, available):
    """Give each of the two valid proposals its best incumbent delivery schedule."""
    support = []
    for selected, proposal in enumerate(proposals):
        count = 0
        for index, identity in enumerate(available):
            directory = root / f"fixed-{selected}-{identity}"
            store = Store(directory, genesis, validator=identity, keys=wallets[identity], crypto=crypto)
            try:
                if index < 2:
                    store.vote(proposals[index])
                try:
                    vote = store.vote(proposal)
                except NodeError as error:
                    if "durably locked to a different proposal" not in str(error):
                        raise
                else:
                    store.ledger.validate_vote(proposal, vote)
                    count += 1
            finally:
                store.close()
        support.append(count)
    return support


def _pause_uncommitted_lock(path, genesis, proposals, validator, keys, proof, staged):
    crypto = OpenSSLCrypto()
    rules = _Rules(genesis, proposals, crypto, validator_count=len(genesis["validators"]))
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        signer = _Signer(db, rules, validator, keys)

        def before_commit(statement):
            if statement == "COMMIT":
                staged.value = 1
                time.sleep(15)

        db.set_trace_callback(before_commit)
        signer.vote(proof["round"], "precommit", proof["proposal"], proof)


def _check_interrupted_write(root, cohort, rules, identity, keys, proof):
    path = root / "interrupted-round.sqlite3"
    staged = cohort.context.Value("b", 0, lock=False)
    process = cohort.context.Process(target=_pause_uncommitted_lock,
                                     args=(path, cohort.genesis, cohort.proposals, identity, keys, proof, staged))
    process.start()
    try:
        cohort.wait(lambda: staged.value or process.exitcode is not None, "staged signer transaction")
        if not staged.value or process.exitcode is not None:
            raise LedgerError("the signer did not reach its precommit transaction before interruption")
        process.kill()
        process.join(timeout=4)
        if process.is_alive():
            raise LedgerError("the isolated write test process did not stop")
    finally:
        if process.is_alive():
            process.kill()
            process.join(timeout=4)
        process.close()
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        signer = _Signer(db, rules, identity, keys)
        if db.execute("SELECT 1 FROM votes").fetchone() is not None:
            raise LedgerError("an interrupted write unexpectedly published a durable vote")
        vote = signer.vote(proof["round"], "precommit", proof["proposal"], proof)
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        reopened = _Signer(db, rules, identity, keys)
        if reopened.vote(proof["round"], "precommit", proof["proposal"]) != vote:
            raise LedgerError("the retried vote failed exact signature retention")


class _Cohort:
    def __init__(self, root, genesis, proposals, wallets, scenario, *, runner=run_peer):
        self.root, self.genesis, self.proposals = root, genesis, proposals
        self.roster = tuple(sorted(wallets))
        self.scenario = scenario
        self.runner = runner
        self.context = multiprocessing.get_context("spawn")
        # A SIGKILL can strand a semaphore held by the killed process. The
        # harness publishes one-way flags and needs no shared process lock.
        self.start_rounds = self.context.Value("b", 0, lock=False)
        self.stop = self.context.Value("b", 0, lock=False)
        self.members = {}
        self.reservations = {}
        self.endpoints = {}
        for identity, keys in wallets.items():
            save_wallet(root / identity / "wallet.json", keys)
            reserved = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            reserved.bind(("127.0.0.1", 0))
            self.reservations[identity] = reserved
            self.endpoints[identity] = reserved.getsockname()[1]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.stop.value = 1
        for process, _ in self.members.values():
            process.join(timeout=4)
            if process.is_alive():
                process.kill()
                process.join(timeout=4)
            process.close()
        for reservation in self.reservations.values():
            reservation.close()

    def start(self, identities):
        new = []
        for identity in identities:
            ready = self.context.Value("b", 0, lock=False)
            process = self.context.Process(target=self.runner, name=identity,
                                           args=(identity, self.reservations[identity], self.endpoints,
                                                 self.genesis, self.proposals, self.root, self.scenario,
                                                 ready, self.start_rounds, self.stop))
            process.start()
            self.members[identity] = process, ready
            new.append(ready)
        self.wait(lambda: all(flag.value for flag in new), "peer startup")

    def stop_role(self, identity):
        process, _ = self.members.pop(identity)
        pid = process.pid
        process.kill()
        process.join(timeout=4)
        if process.is_alive():
            raise LedgerError("the prior peer still holds the signer store")
        process.close()
        return pid

    def restart(self, identity):
        before = self.stop_role(identity)
        self.start((identity,))
        return before, self.members[identity][0].pid

    def wait(self, predicate, condition):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            for process, _ in self.members.values():
                if process.exitcode is not None:
                    raise LedgerError(f"{process.name} exited before {condition} (status {process.exitcode})")
            observed = predicate()
            if observed:
                return observed
            time.sleep(0.025)
        raise LedgerError(f"peers did not complete {condition} within the fixture budget")

    def packets(self, identity):
        return pull(self.endpoints[identity])

    def done(self, expected):
        def present():
            paths = [self.root / validator / "receipt.json" for validator in expected]
            if all(path.exists() for path in paths):
                return [read_json(path) for path in paths]
        return self.wait(present, "native finality")


def _lock_at(cohort, identity, number, proposal, quorum):
    def observed():
        packets = cohort.packets(identity)
        for item in packets:
            if item["kind"] == "precommit" and item["round"] == number and item["validator"] == identity:
                return {"vote": item, "prevotes": _proof(packets, "prevote", number, proposal, quorum)}
    return cohort.wait(observed, f"authentic lock in round {number}")


def _recorded_proposal(cohort, identity, number):
    def observed():
        return next((packet for packet in cohort.packets(identity)
                     if packet["kind"] == "proposal" and packet["round"] == number
                     and packet["validator"] == identity), None)
    return cohort.wait(observed, f"signed proposal in round {number}")


def run_scenario(validators, scenario, output, crypto=None):
    if scenario not in SCENARIOS:
        raise LedgerError("unknown distributed qualification scenario")
    backend = crypto if crypto is not None else OpenSSLCrypto()
    genesis, proposals, wallets = _fixture(backend, validators)
    rules = _Rules(genesis, proposals, backend, validator_count=validators)
    roster = tuple(sorted(wallets))
    quorum = rules.ledger.quorum
    started = time.monotonic()
    observed_locks = []
    measurements = {}
    with TemporaryDirectory(prefix="cryptogenesis-distributed-") as directory, ExitStack() as stack:
        root = Path(directory)
        cohort = stack.enter_context(_Cohort(root, genesis, proposals, wallets, scenario))
        if scenario == "proposer-loss":
            initial = roster[1:quorum]
            cohort.start(initial)
            cohort.start_rounds.value = 1
            cohort.wait(lambda: all(any(packet["kind"] == "timeout" and packet["round"] == 0
                                        for packet in cohort.packets(identity)) for identity in initial),
                        "subquorum signed timeouts")
            if any((root / identity / "receipt.json").exists() for identity in initial):
                raise LedgerError("subquorum unexpectedly certified a block")
            measurements["initial_reachable"] = len(initial)
            measurements["observed_subquorum_halt"] = True
            cohort.start(roster[quorum:])
            cohort.done(roster[1:])
            cohort.start((roster[0],))
            receipts = cohort.done(roster)
            measurements["late_proposer_installed_certified_tip"] = True
        else:
            cohort.start(roster)
            cohort.start_rounds.value = 1
            first = _lock_at(cohort, roster[0], 0, rules.proposals[0], quorum)
            observed_locks.append(first)
            before, after = cohort.restart(roster[0])
            if before == after or first["vote"] not in cohort.packets(roster[0]):
                raise LedgerError("restart did not recover the exact persisted precommit")
            observed_locks.append(_lock_at(cohort, roster[1], 1, rules.proposals[1], quorum))
            receipts = cohort.done(roster[:quorum])
            if receipts[0]["reloaded_lock"] != first["vote"]:
                raise LedgerError("returning validator finality lacks its original restored lock")
            if any((root / identity / "receipt.json").exists() for identity in roster[quorum:]):
                raise LedgerError("a partitioned validator unexpectedly committed")
            support = _fixed_lock_control(backend, genesis, proposals, wallets, root, roster[:quorum])
            if any(count != quorum - 1 for count in support):
                raise LedgerError("the fixed-lock competitor did not match the measured split")
            _check_interrupted_write(root, cohort, rules, roster[0], wallets[roster[0]], first["prevotes"])
            measurements.update({"matched_fixed_lock_support": support, "fixed_lock_threshold": quorum,
                                 "restored_exact_lock_after_sigkill": True,
                                 "rolled_back_interrupted_write_and_retained_retry": True,
                                 "partitioned_validators": validators - quorum})
        if len({entry["pid"] for entry in receipts}) != len(receipts):
            raise LedgerError("validator decisions did not come from separate processes")
        first = receipts[1] if scenario == "proposer-loss" else receipts[0]
        body = first["native_block"]["body"]
        if any(entry["native_block"]["body"] != body or entry["balance"] != first["balance"] for entry in receipts):
            raise LedgerError("native peers diverged")
        rounds = (1,) if scenario == "proposer-loss" else (0, 1, 2)
        proposer_records = [_recorded_proposal(cohort, roster[number], number) for number in rounds]
        bundle = {"format": FORMAT, "scenario": scenario, "genesis": genesis, "proposals": proposals,
                  "round_finality": first["finality"], "native_block": first["native_block"],
                  "timeout_proofs": first["timeout_proofs"], "locked_rounds": observed_locks,
                  "leader_proposals": proposer_records}
        report = verify_bundle(bundle, backend)
        report.update(measurements, committed_processes=len(receipts),
                      elapsed_milliseconds=round((time.monotonic() - started) * 1000), openssl=backend.version)
        output.mkdir(parents=True, exist_ok=True)
        write_json(output / "rounds.json", bundle)
        write_archive(output / "ledger.jsonl", genesis, [first["native_block"]])
        verified = verify_archive(output / "ledger.jsonl", expected_chain_id=rules.ledger.chain_id,
                                  expected_tip=report["tip"], crypto=backend)
        if verified.height != 1:
            raise LedgerError("native archive replay did not reach the certified height")
        write_json(output / "report.json", report)
    return report


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--output", type=Path, help="new directory for public evidence and native replay archives")
    inputs.add_argument("--verify", type=Path, help="replay an exported rounds.json")
    parser.add_argument("--validators", type=int, choices=(4, 7), action="append")
    parser.add_argument("--scenario", choices=SCENARIOS, action="append")
    args = parser.parse_args(argv)
    if args.verify:
        report = verify_bundle(read_json(args.verify))
    else:
        args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
        report = [run_scenario(count, scenario, args.output / f"{count}-{scenario}")
                  for count in (args.validators or (4, 7)) for scenario in (args.scenario or SCENARIOS)]
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
