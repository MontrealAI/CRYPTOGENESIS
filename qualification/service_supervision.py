"""Report operator-loop readiness and watchdog progress to the local supervisor."""

from contextlib import ExitStack
import os
import socket


def poll_operator(peer, stopping, *, wait_interval=None):
    # A separate heartbeat thread could hide a blocked validator loop.
    endpoint = os.environ.get("NOTIFY_SOCKET")
    watchdog_pid = os.environ.get("WATCHDOG_PID")
    watchdog_interval = None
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
                microseconds = int(os.environ.get("WATCHDOG_USEC", "0"))
                if microseconds < 0:
                    raise ValueError("operator watchdog interval cannot be negative")
                if microseconds > 0:
                    watchdog_interval = microseconds / 2_000_000
        ready = False
        delay = 0.04
        while not stopping.wait(delay):
            peer.poll()
            if wait_interval is not None:
                delay = wait_interval()
                if watchdog_interval is not None:
                    delay = min(delay, watchdog_interval)
            if channel is None or stopping.is_set():
                continue
            if not ready:
                channel.sendto(b"READY=1", endpoint)
                ready = True
            elif watchdog_interval is not None:
                # The next poll may need its full watchdog budget.
                channel.sendto(b"WATCHDOG=1", endpoint)
