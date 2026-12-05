"""Run one installed Prague V5 replay, optionally interrupting its test supervisor."""

from argparse import ArgumentParser, REMAINDER
import json
import os
from pathlib import Path
from runpy import run_path
from selectors import EVENT_READ, PollSelector
import signal
import sys
from time import perf_counter_ns
from unittest.mock import patch

from qualification.agijobmanager_head_to_head import native_lifecycle
from sovereign_compute import prague_state_execution as execution
from sovereign_compute.isolated_vm import WorkerUnavailable
from sovereign_compute.prague_worker_supervisor import PragueWorkerSupervisor


def interrupted_replay(replay_script, replay_args, selected_launch, replay_output):
    """Interrupt only the supervisor created for this public, keyless fixture."""
    original_launch = PragueWorkerSupervisor.start_guest
    original_exchange = execution._exchange
    launched = 0
    target = None
    fault = None

    def track_launch(self, *args, **kwargs):
        nonlocal launched, target
        guest = original_launch(self, *args, **kwargs)
        launched += 1
        if launched == selected_launch:
            target = self.slots[0].process, guest
        return guest

    def interrupt_at_state_read(request, account_lookup, slot_lookup):
        def read_account(address):
            nonlocal fault
            if target is not None and fault is None:
                supervisor, guest = target
                started = perf_counter_ns()
                child_id = os.pidfd_open(guest.pid)
                try:
                    with PollSelector() as selector:
                        selector.register(child_id, EVENT_READ)
                        supervisor.kill()
                        if supervisor.wait(timeout=5) != -signal.SIGKILL or not selector.select(5):
                            raise AssertionError("the isolated guest survived supervisor termination")
                finally:
                    os.close(child_id)
                fault = {"guest_launch": launched, "supervisor_exit": -signal.SIGKILL,
                         "child_exit_confirmed": True, "fault_cleanup_ns": perf_counter_ns() - started}
            return account_lookup(address)

        return original_exchange(request, read_account, slot_lookup)

    with patch.object(execution, "_exchange", interrupt_at_state_read), patch.object(
        PragueWorkerSupervisor, "start_guest", track_launch
    ), patch.object(sys, "argv", [str(replay_script), *replay_args]):
        try:
            run_path(str(replay_script), run_name="__main__")
        except WorkerUnavailable as error:
            if fault is None or replay_output.exists():
                raise
            fault["worker_refused"] = str(error)
            fault["complete_verification_report_committed"] = False
            return fault
    raise AssertionError("the interrupted verification completed without a worker refusal")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", required=True, type=Path)
    parser.add_argument("--fault-launch", type=int)
    parser.add_argument("--fault-output", type=Path)
    parser.add_argument("replay_args", nargs=REMAINDER)
    args = parser.parse_args()
    replay_args = args.replay_args
    if not replay_args or replay_args[0] != "--":
        parser.error("separate replay arguments with --")
    replay_args = replay_args[1:]
    if not args.reference_source.is_dir():
        parser.error("provide the frozen qualification fixture directory")
    native_lifecycle.DIRECTORY = args.reference_source / "qualification" / "agijobmanager_head_to_head"
    replay_script = Path(__file__).with_name("supervised_replay.py")

    if args.fault_launch is None:
        with patch.object(sys, "argv", [str(replay_script), *replay_args]):
            run_path(str(replay_script), run_name="__main__")
        return
    if args.fault_launch < 1 or not args.fault_output or replay_args.count("--output") != 1:
        parser.error("fault control needs an exact launch and fresh output paths")
    replay_output = Path(replay_args[replay_args.index("--output") + 1])
    if replay_output.exists():
        parser.error("use a new replay output for the fault trial")
    fault = interrupted_replay(replay_script, replay_args, args.fault_launch, replay_output)
    with args.fault_output.open("x") as stream:
        json.dump(fault, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
