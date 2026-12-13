"""Opt-in TEST diagnostics. Enter trial BEFORE exact_io.producer. No dispatch."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from subprocess import PIPE, Popen
import sys
from time import monotonic_ns
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import return_worker
import page_worker
import follower_phases as phases
from duty_cpu import snapshot
from follower_wake import Wake, candidate
from exact_ladder import geometry, require


def serve(fd, n):
    """One board per fork family. Never place or signal a process."""
    allowed = os.sched_getaffinity(0)
    board = Wake()
    base = candidate(return_worker.Returning, board)

    class Checked(base):
        def _open_store(self, *args, **kwargs):
            require(os.sched_getaffinity(0) == allowed, "unexpected opening CPU set")
            try:
                return super()._open_store(*args, **kwargs)
            finally:
                require(os.sched_getaffinity(0) == allowed, "opening CPU set changed")

    try:
        require(page_worker.codec.MAX_BYTES == 2048*1024, "unpriced TEST page allowance")
        with page_worker.candidate(Checked, duties=geometry(n)) as paged, \
                phases.instrument(paged, return_worker.join.JoinStore, fd, geometry(n)) as metered, \
                patch.object(return_worker.join, "JoinNode", metered):
            return_worker.worker.serve()
    finally:
        board.slot.close()


def combined_pool(campaign):
    class Combined(campaign.OperatorPool):
        def __init__(self):
            fd = phases.descriptor()
            n = os.fstat(fd).st_size // phases.ROW.size
            self.server = Popen([sys.executable, "-IB", str(Path(__file__).resolve()), "worker", str(fd), str(n)],
                                pass_fds=(fd,),
                                stdin=PIPE, stdout=PIPE, text=True)
    return Combined


def placement(peers, expected):
    """Read only worker leaders, never change affinity. Check before and after cold return."""
    pids = {role: w.pid for role, w in peers.peers.items()}
    require(set(pids) == set(peers.roles) and len(set(pids.values())) == len(peers.roles),
            "missing or aliased worker")
    for pid in pids.values():
        require(type(pid) is int and pid > 0 and os.sched_getaffinity(pid) == expected,
                "worker CPU set changed")
    return pids


@contextmanager
def trial(campaign, stage, trace):
    """Write a separate, exclusive diagnostic trace. No eligibility decision.

    Observe only reads the installed wait already made. The first observed
    status is an upper bound on convergence, affected by short-circuit order.
    An absent sample is unknown. Never infer certification from status.
    """
    require(sys.flags.isolated and __debug__ and stage == geometry(stage["operators"]),
            "isolated exact TEST only")
    collect, status = campaign.Peers.collect, campaign.Peers.status
    recovery = campaign.recover_with_cold_cache
    allowed = os.sched_getaffinity(0)
    prior = None
    anchor = None
    with phases.channel(stage["operators"]) as fd, Path(trace).open("x", encoding="utf8") as sink:
        def emit(**data):
            print(json.dumps(data, sort_keys=True, separators=(",", ":")), file=sink, flush=True)

        def cold(peers, parked, plan):
            # Keep the installed corruption, provider-drop, journal and latency
            # checks intact. This observer has no timeout or retry of its own.
            require(peers.chain.height == stage["settlement"], "unexpected recovery parent")
            start_worker = campaign.Peers.start
            started = ready = None

            def launch(owner, role):
                nonlocal started
                if owner is peers and role == parked:
                    require(started is None, "repeated cold worker launch")
                    started = monotonic_ns()
                return start_worker(owner, role)

            def seen(owner, role):
                nonlocal ready
                row = status(owner, role)
                if (owner is peers and role == parked and started is not None
                        and ready is None and row.get("tip") == peers.chain.tip):
                    ready = monotonic_ns()
                return row

            complete = False
            try:
                with patch.object(campaign.Peers, "start", launch), patch.object(campaign.Peers, "status", seen):
                    result = recovery(peers, parked, plan)
                require(ready is not None and peers.chain.height == stage["first"]-1,
                        "missing cold return observation")
                complete = True
                return result
            finally:
                emit(cold_start_ns=started, cold_seen_ns=ready, complete=complete,
                     height=peers.chain.height, role=parked)

        def measured(peers, item, label, *, already_submitted=None):
            nonlocal prior, anchor
            h = peers.chain.height + 1
            if not stage["handoff"] <= h <= stage["last"]:
                return collect(peers, item, label, already_submitted=already_submitted)
            require(len(peers.roles) == stage["operators"], "wrong runtime count")
            outgoing = frozenset(peers.chain._state["validators"])
            start = monotonic_ns() if already_submitted is None else round(already_submitted * 1e9)
            first = {}
            masks = None
            if h in (stage["handoff"], stage["settlement"], stage["first"], stage["last"]):
                ids = placement(peers, allowed)
                masks = len(ids)
                if h == stage["first"]:
                    anchor = ids
                if h == stage["last"]:
                    require(anchor == ids, "worker changed across duty endpoints")
            if h == stage["handoff"]:
                require(already_submitted is not None, "missing handoff clock")
                prior = start
            if h == stage["settlement"]:
                require(already_submitted is not None and prior is not None and prior <= start,
                        "missing overlapping payment clock")

            def read(owner, role):
                row = status(owner, role)
                if owner is peers and role not in first and row.get("height", -1) >= h:
                    first[role] = monotonic_ns() - start
                return row

            samples = {}
            done = False
            try:
                if h >= stage["first"]:
                    samples["cpu_before"] = snapshot(peers, allowed)
                with patch.object(campaign.Peers, "status", read):
                    seal = collect(peers, item, label, already_submitted=already_submitted)
                if h >= stage["first"]:
                    samples["cpu_after"] = snapshot(peers, allowed)
                done = True
                return seal
            finally:
                end = monotonic_ns()
                incoming = frozenset(peers.chain._state["validators"]) if done else None
                voters = outgoing | incoming if done else None
                if done and h >= stage["first"]:
                    samples["follower_phases"] = phases.read(fd, stage["operators"], set(peers.peers)-voters)
                emit(height=h, complete=done, **samples, start_ns=start, end_ns=end,
                     payment_offset_ns=start-prior if h == stage["settlement"] else None,
                     checked_leader_masks=masks, outstanding=sorted(set(peers.peers)-first.keys()),
                     first_seen_ns=first, adjacent=sorted(voters) if done else None,
                     follower_last_ns=max((v for k,v in first.items() if k not in voters),
                                          default=None) if done else None)

        with patch.object(return_worker.join, "pool_type", combined_pool), \
                patch.object(campaign, "recover_with_cold_cache", cold), \
                patch.object(campaign.Peers, "collect", measured):
            yield


if __name__ == "__main__":
    require(sys.flags.isolated and __debug__ and len(sys.argv) == 4 and sys.argv[1] == "worker", "TEST worker only")
    serve(int(sys.argv[2]), int(sys.argv[3]))
