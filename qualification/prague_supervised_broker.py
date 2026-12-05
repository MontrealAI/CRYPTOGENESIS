"""Explicit launch seam for qualification of the authenticated Prague broker.

The admitted V5 adapter fingerprints its own source. This qualification
broker retains its wire protocol and bounds while exercising an explicitly
selected launcher. It has no native admission or service entry point.
"""

from contextlib import contextmanager
from functools import partial
from pathlib import Path
from socket import socketpair
from subprocess import DEVNULL, Popen, SubprocessError
import sys
from time import monotonic

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import _object
from sovereign_compute import evm, prague, prague_state_execution, prague_state_intent
from sovereign_compute.isolated_vm import WorkerUnavailable


MAX_STATE_REPLY_BYTES = prague_state_execution.MAX_STATE_REPLY_BYTES


def exchange(request, account_lookup, slot_lookup, *, start_worker=Popen):
    """Broker one worker request using a launcher selected by trusted code."""
    deadline = monotonic() + prague._DEADLINE
    accounts, slots = set(), set()
    remaining_bytes = MAX_STATE_REPLY_BYTES
    parent, child = socketpair()
    with parent, child, parent.makefile("rb") as stream:
        process = None
        try:
            worker = Path(prague_state_execution.__file__).with_name("prague_state_worker.py")
            process = start_worker([sys.executable, "-I", "-B", str(worker)], stdin=child, stdout=child,
                                   stderr=DEVNULL, close_fds=True, env={"LANG": "C"})
            child.close()
            encoded = canonical(request) + b"\n"
            for _ in range(prague.MAX_ADDRESSES + prague_state_intent.MAX_SLOT_READS + 1):
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise TimeoutError("authenticated Prague worker deadline exceeded")
                parent.settimeout(remaining)
                parent.sendall(encoded)
                line = stream.readline(MAX_BYTES + 2)
                if not line.endswith(b"\n"):
                    raise ValueError("incomplete authenticated Prague worker frame")
                message = _object(loads(line[:-1]), label="authenticated Prague worker frame")
                if set(message) == {"result"}:
                    if process.wait(timeout=max(0, deadline - monotonic())):
                        raise ValueError("authenticated Prague worker failed")
                    return message["result"], accounts, slots
                if set(message) == {"read"}:
                    address = message["read"]
                    evm.hex_bytes(address, 20, exact=20, label="account read address")
                    if address in accounts or len(accounts) >= prague.MAX_ADDRESSES:
                        raise ValueError("unexpected authenticated Prague account read")
                    accounts.add(address)
                    reply = {"row": account_lookup(address)}
                else:
                    _object(message, {"slot"}, "Prague slot request")
                    coordinate = message["slot"]
                    if type(coordinate) is not list or len(coordinate) != 2:
                        raise ValueError("invalid authenticated Prague slot coordinate")
                    address, key = coordinate
                    raw = evm.hex_bytes(address, 20, exact=20, label="slot account address")
                    evm.hex_bytes(key, 32, exact=32, label="slot read key")
                    pair = (address, key)
                    if (address not in accounts or raw.startswith(evm.ADDRESS_PREFIX) or pair in slots
                            or len(slots) >= prague_state_intent.MAX_SLOT_READS):
                        raise ValueError("unexpected authenticated Prague slot read")
                    slots.add(pair)
                    reply = {"word": slot_lookup(address, key)}
                encoded = canonical(reply) + b"\n"
                remaining_bytes -= len(encoded)
                if remaining_bytes < 0:
                    raise ValueError("authenticated Prague state replies exceed the broker budget")
            raise ValueError("authenticated Prague worker exhausted the exchange")
        except (OSError, SubprocessError, ValueError) as error:
            raise WorkerUnavailable("isolated authenticated Prague worker unavailable") from error
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()


@contextmanager
def supervised(*, specification, dependencies, workers=1):
    """Open the supervised qualification broker using independently pinned inputs."""
    if sys.platform != "linux":
        raise OSError("supervised Prague qualification requires Linux")
    from .prague_worker_supervisor import PragueWorkerSupervisor

    source = Path(prague_state_execution.__file__).resolve().parents[1]
    with PragueWorkerSupervisor(source, specification=specification,
                                dependencies=dependencies, workers=workers) as supervisor:
        yield partial(exchange, start_worker=supervisor.start_guest)
