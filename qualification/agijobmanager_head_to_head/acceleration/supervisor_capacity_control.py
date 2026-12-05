"""Bounded offline overload and deadline control for the Prague worker pool."""

from argparse import ArgumentParser
from contextlib import ExitStack
import json
from pathlib import Path
import signal
import socket
from time import monotonic, sleep
from unittest.mock import patch

from sovereign_compute import prague_state_execution as execution
from sovereign_compute.isolated_vm import WorkerUnavailable
from tests.test_prague_worker_supervisor import _fixture, _launch, _pool


_PRESSURE_SECONDS = 10
_MAX_ATTEMPTS = 500


def exercise():
    baseline = _fixture(37)
    with ExitStack() as stack:
        pool = stack.enter_context(_pool(2))
        stack.enter_context(patch.object(execution, "Popen", pool.start_guest))
        guests = []
        for _ in range(2):
            parent, child = socket.socketpair()
            stack.enter_context(parent)
            stack.enter_context(child)
            guests.append(_launch(pool, child))

        # Withhold the first frame on both genuine guest sockets. The profile
        # deadline still applies while their broker channels are idle.
        start = monotonic()
        refused = 0
        while monotonic() - start < _PRESSURE_SECONDS:
            if refused == _MAX_ATTEMPTS:
                raise ValueError("capacity test attempt bound exceeded")
            try:
                _fixture(37)
            except WorkerUnavailable:
                refused += 1
            else:
                raise ValueError("oversubscribed launch returned an application outcome")
            sleep(0.025)
        pressure_ns = int((monotonic() - start) * 1_000_000_000)

        if any(guest.poll() is not None for guest in guests):
            raise ValueError("capacity stopped being saturated before the pressure window closed")
        statuses = [guest.wait(timeout=9) for guest in guests]
        exit_ns = int((monotonic() - start) * 1_000_000_000)
        if statuses != [-signal.SIGKILL] * 2:
            raise ValueError("wall deadline failed to terminate and reap both blocked guests")
        if _fixture(37) != baseline:
            raise ValueError("post-timeout outcome differs from the one-shot fallback")

    return {"schema": "sovereign.prague-supervisor-capacity-control/v1",
            "environment": "isolated Linux process test",
            "configured_slots": 2, "held_guests": len(guests), "unexpected_results": 0,
            "pressure_elapsed_ns": pressure_ns, "attempts_refused": refused,
            "time_to_both_exits_ns": exit_ns, "child_exit_statuses": statuses,
            "followup_matches_stock": True}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    evidence = exercise()
    with args.output.open("x") as output:
        json.dump(evidence, output, indent=2)
        output.write("\n")
    print(json.dumps(evidence))


if __name__ == "__main__":
    main()
