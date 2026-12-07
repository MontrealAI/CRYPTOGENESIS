"""Report operator-loop readiness and watchdog progress to the local supervisor."""

from contextlib import ExitStack
import os
import socket
from time import monotonic


def poll_operator(peer, stopping):
    # A separate heartbeat thread could hide a blocked validator loop.
    endpoint = os.environ.get("NOTIFY_SOCKET")
    watchdog_pid = os.environ.get("WATCHDOG_PID")
    period = 0
    with ExitStack() as stack:
        channel = None
        if endpoint:
            if endpoint.startswith("@"):
                endpoint = "\0" + endpoint[1:]
            elif not endpoint.startswith("/"):
                raise ValueError("operator supervisor requires a local notification socket")
            channel = stack.enter_context(socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM))
            channel.settimeout(1)
            if watchdog_pid is None or watchdog_pid == str(os.getpid()):
                period = int(os.environ.get("WATCHDOG_USEC", "0")) / 2_000_000
                if period < 0:
                    raise ValueError("operator watchdog interval cannot be negative")
        ready = False
        next_ping = 0
        while not stopping.wait(0.04):
            peer.poll()
            if channel is None or stopping.is_set():
                continue
            now = monotonic()
            if not ready:
                channel.sendto(b"READY=1", endpoint)
                ready = True
                next_ping = now + period
            elif period and now >= next_ping:
                channel.sendto(b"WATCHDOG=1", endpoint)
                next_ping = now + period
