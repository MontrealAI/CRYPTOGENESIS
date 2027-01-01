"""Run the installed read-only TEST follower. Restart only abnormal process exits."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("install", type=Path)
    parser.add_argument("settings", type=Path)
    parser.add_argument("pin")
    parser.add_argument("data", type=Path)
    parser.add_argument("--receipt")
    parser.add_argument("--loopback", action="store_true", help="disposable TEST exercise only")
    args = parser.parse_args()
    os.umask(0o077)
    stopped = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stopped.set())
    command = [sys.executable, "-IB", str(args.install.resolve() / "launch.py"),
               "watch", str(args.settings.resolve()), args.pin, str(args.data.absolute())]
    if args.receipt is not None:
        command.extend(["--receipt", args.receipt])
    if args.loopback:
        command.append("--loopback")
    delay = 1
    while not stopped.is_set():
        start = time.monotonic()
        with subprocess.Popen(command, stdin=subprocess.DEVNULL) as child:
            if args.loopback:
                print(json.dumps(dict(scope="isolated-test", observer_pid=child.pid, signing=False)), flush=True)
            try:
                while child.poll() is None and not stopped.wait(0.25):
                    pass
            finally:
                if child.poll() is None:
                    child.terminate()
                    try:
                        child.wait(10)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.wait()
        if stopped.is_set():
            return 0
        if child.returncode >= 0 or child.returncode in (-signal.SIGINT, -signal.SIGTERM):
            return child.returncode if child.returncode >= 0 else 0
        if time.monotonic() - start >= 300:
            delay = 1
        print(json.dumps(dict(status="hold", signing=False, signal=-child.returncode,
                              retry_seconds=delay, action="restart_observer")), flush=True)
        stopped.wait(delay)
        delay = min(300, 2*delay)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
