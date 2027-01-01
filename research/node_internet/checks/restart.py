"""Crash only our own disposable follower process, then compare both receipts."""
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[3]
src = root / "docs/node-internet"


def line(process):
    if not select.select([process.stdout], [], [], 100)[0]:
        raise TimeoutError("no report")
    return json.loads(process.stdout.readline())


def check(app, home):
    with subprocess.Popen([app/"omega-follow", "fixture"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as fixture:
        try:
            data = line(fixture)
            args = [sys.executable, "-IB", src/"Watch.py", app, data["settings"], data["pin"],
                    home, "--loopback", "--receipt", data["receipt"]]
            with subprocess.Popen(args, stdout=subprocess.PIPE, bufsize=0) as watcher:
                try:
                    child = line(watcher)["observer_pid"]
                    before = line(watcher)
                    assert before["status"] == "verified" and before["advanced"] == 2
                    os.kill(int(child), signal.SIGKILL)
                    event = line(watcher)
                    assert event["action"] == "restart_observer" and event["signal"] == signal.SIGKILL
                    assert line(watcher)["observer_pid"] != child
                    after = line(watcher)
                    assert after["verified"] == before["verified"] and after["advanced"] == 0
                    assert after["receipt_found"] and after["signing"] is False
                finally:
                    watcher.terminate()
                    assert watcher.wait(timeout=20) == 0
            args[5] = "0"*64
            refused = subprocess.run(args, capture_output=True, timeout=30)
            assert refused.returncode == 2 and json.loads(refused.stdout.splitlines()[-1])["status"] == "hold"
            return dict(hosts=1, initial=2, restart_event=event, duplicate_advances=0,
                        same_receipt=True, wrong_pin_stopped=True, public_network=False)
        finally:
            fixture.stdin.close()
            fixture.wait(timeout=30)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    with TemporaryDirectory() as tmp:
        app = Path(tmp) / "installed"
        subprocess.run([sys.executable, "-IB", src/"Install.py", app], check=True, stdout=subprocess.PIPE)
        print(json.dumps(check(app, Path(tmp)/"state"), indent=2))
