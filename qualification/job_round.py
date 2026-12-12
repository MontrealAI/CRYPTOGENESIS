"""Two disjoint peer groups for one local, round-zero rotating TEST Job seal.

This is a single-administrator qualification path. No remote signing interface,
no changes to Peer vote locks, quorum policy, proof verification or consensus.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
import os
import sqlite3
from threading import Barrier, BrokenBarrierError
from time import thread_time_ns
from types import SimpleNamespace

from cryptogenesis import wallet
from sovereign_compute import job_cohort

from .distributed_peer import Peer, leader
from .live_admission import LiveRoutes
from .unified_network import SUSTAINED_SEAL_FORMAT, verify_certified
from .validation_transcendence import require


def _together(run, helper_cpu, metrics):
    """Both branches must complete. Unblock the other on any journal or signing failure."""
    join = Barrier(2, timeout=30)

    def participant(index):
        start = thread_time_ns()
        try:
            if index and helper_cpu is not None:
                # This dedicated thread exits before returning to the caller.
                os.sched_setaffinity(0, {helper_cpu})
                require(os.sched_getaffinity(0) == {helper_cpu}, "helper affinity differs")
            run(index, join.wait)
        except BaseException:
            join.abort()
            raise
        finally:
            if index:
                metrics["helper_cpu_ns"] = thread_time_ns()-start

    with ThreadPoolExecutor(max_workers=1) as helper:
        other = helper.submit(participant, 1)
        try:
            participant(0)
        except BrokenBarrierError:
            other.result()
            raise
        other.result()


def certify(chain, intents, keys, journals, helper_crypto, journal_factory, row, side, *, helper_cpu=None):
    """Create and verify a seal before advancing. The caller owns the producer journals."""
    require(chain.committee_test and chain.quorum == 4 and len(intents) == 2, "requires paired TEST Jobs")
    require(helper_crypto is not chain.crypto and row is not side, "independent helper required")
    body = job_cohort.prepare_stage(chain, intents)
    height = body["height"]
    roster = sorted(chain._state["validators"])
    proposer = leader(roster, 0, height)
    voters = [proposer, *(v for v in roster if v != proposer)][:chain.quorum]
    groups = voters[:2], voters[2:]
    # Independent verification memos. No cross-thread connection or Peer access.
    fork = chain.fork(reuse_proposal=False)
    fork.crypto = helper_crypto
    exchange = [{}, {}]

    def sign_group(index, wait):
        local = (chain, fork)[index]
        roles = groups[index]
        own = exchange[index]
        rules = LiveRoutes(local, governed=True)
        commitment = rules.add(body)
        own["anchor"] = rules.anchor
        with ExitStack() as stack:
            peers = {}
            for name in roles:
                path = journals/f"{name}-{height}.sqlite3"
                db = stack.enter_context(closing(sqlite3.connect(path, isolation_level=None, factory=journal_factory)))
                db.row = (row, side)[index]
                require(db.execute("PRAGMA synchronous").fetchone()[0] >= 2, "FULL journal required")
                peers[name] = Peer(name, None, db, rules, [body], keys[name], SimpleNamespace(), None)
            if not index:
                peers[proposer].send("proposal", round=0, proposal=commitment, prior=-1)
                own["proposal"] = peers[proposer].own["proposal", 0]
            wait()
            require(rules.anchor == exchange[0]["anchor"], "different certified parent")
            for peer in peers.values():
                peer.receive(exchange[0]["proposal"])
                peer.cast("prevote", commitment)
            for phase in ("prevote", "precommit"):
                own[phase] = [peer.own[phase, 0] for peer in peers.values()]
                wait()
                for peer in peers.values():
                    for group in exchange:
                        for packet in group[phase]:
                            peer.receive(packet)
                proof = peers[roles[0]].proof(phase, 0, commitment)
                require(proof and set(proof["signatures"]) == set(voters), "incomplete phase")
                own[phase+"s"] = proof
                if phase == "prevote":
                    for peer in peers.values():
                        peer.cast("precommit", commitment, proof)
            own["certificate"] = {}
            message = local.finality_message(body)
            for role, peer in peers.items():
                peer._remember_finality(own["precommits"])
                require(peer.lock()[1] == commitment, "missing durable precommit")
                signatures = wallet.sign_message(local.crypto, keys[role], message)
                peer.send("application", proposal=commitment, signatures=signatures)
                own["certificate"][role] = peer.own["application", None]["signatures"]

    _together(sign_group, helper_cpu, side)
    a, b = exchange
    require(all(a[k] == b[k] for k in ("anchor", "prevotes", "precommits")), "peer group disagreement")
    seal = dict(format=SUSTAINED_SEAL_FORMAT, anchor=a["anchor"], proposal=a["proposal"],
                prevotes=a["prevotes"], precommits=a["precommits"], timeouts=[], prior_prevotes=None,
                native_block=dict(body=body, certificate=a["certificate"] | b["certificate"]),
                candidates=[body], lock_observations=[])
    return verify_certified(chain, seal), seal
