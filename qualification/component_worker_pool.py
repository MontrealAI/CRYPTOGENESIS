"""Fork separate TEST operators from a pristine, preloaded interpreter over anonymous pipes."""

import ctypes
import json
import gc
import os
from pathlib import Path
import signal
import sys
import traceback

from .component_operator import main as operator_main
from .committee_retirement_cache import PublicCursor


def child(arguments, log, denial_cursor=None):
    # Children inherit public code and immutable public proofs. The driver never runs a
    # wallet in this process or transmits key material over the parent pipe.
    with Path(log).open("ab") as output, open(os.devnull, "rb") as null:
        os.dup2(null.fileno(), 0)
        os.dup2(output.fileno(), 1)
        os.dup2(output.fileno(), 2)
    sys.argv = ["qualification.component_operator", *arguments]
    gc.enable()
    try:
        operator_main(denial_cursor=denial_cursor)
    except BaseException:
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(1)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


def fence_on_parent_exit(launcher):
    """End a disposable Linux TEST worker if its keyless launcher disappears."""
    # Install this immediately after fork. Recheck the original parent PID
    # because a launcher failure between fork and prctl would miss the signal.
    pr_set_pdeathsig = 1
    if (ctypes.CDLL(None).prctl(pr_set_pdeathsig, signal.SIGKILL, 0, 0, 0) != 0
            or os.getppid() != launcher):
        os._exit(1)


def serve():
    children = {}
    cursor = None

    def collect(pid):
        if children[pid] is None:
            seen, status = os.waitpid(pid, os.WNOHANG)
            if seen:
                children[pid] = os.waitstatus_to_exitcode(status)
        return children[pid]

    try:
        for line in sys.stdin:
            request = json.loads(line)
            operation = request["operation"]
            if operation == "observe":
                if cursor is None:
                    cursor = PublicCursor(request["archive"], request["provider"], request["chain_id"])
                value = cursor.advance(request["height"], request["public_seals"])
                if request["height"] % 16 == 0:
                    gc.collect()
            elif operation == "start":
                launcher = os.getpid()
                pid = os.fork()
                if pid == 0:
                    fence_on_parent_exit(launcher)
                    child(request["arguments"], request["log"], cursor)
                children[pid] = None
                value = pid
            elif operation == "poll":
                value = collect(request["pid"])
            elif operation == "signal":
                pid = request["pid"]
                if collect(pid) is None:
                    os.kill(pid, signal.SIGTERM if request["graceful"] else signal.SIGKILL)
                value = None
            else:
                raise ValueError("unsupported local TEST worker command")
            print(json.dumps(value), flush=True)
    finally:
        for pid in children:
            if collect(pid) is None:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)


if __name__ == "__main__":
    # Workers should collect their own objects without dirtying the arena of
    # unchanged imports inherited from this keyless, single-threaded parent.
    gc.disable()
    gc.freeze()
    serve()
