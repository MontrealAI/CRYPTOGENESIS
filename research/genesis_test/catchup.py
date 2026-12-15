"""Test driver only. Change delivery timing or the parent clock, never the peer rules."""
from pathlib import Path
import runpy
import sys
import time
from unittest.mock import patch

from cryptogenesis import codec, wallet


def drain(service):
    """Let the validators finish two queued payments before the gateway samples again."""
    with service.pool._connect() as db:
        rows = db.execute("SELECT envelope FROM envelopes WHERE state='queued' ORDER BY serial").fetchall()
    if len(rows) < 2:
        return False
    if len(rows) != 2:
        raise RuntimeError("expected two queued payments")
    for height, row in enumerate(rows, 4):
        item = codec.loads(row["envelope"])
        if item["body"]["kind"] != "transfer" or not service.relay.offer(item)["accepted"]:
            raise RuntimeError("peer refused queued transfer")
        deadline = time.monotonic() + 40
        while wallet.read_json(service.relay.head)["height"] != height:
            if time.monotonic() > deadline:
                raise RuntimeError("validator certification timed out")
            time.sleep(.1)
    if service.chain.height != 3 or (service.root / "4.json").exists():
        raise RuntimeError("gateway already observed the intermediate block")
    return True


if __name__ == "__main__":
    target = runpy.run_path(str(Path(__file__).with_name("service.py")))
    mode = sys.argv.pop(1)
    if mode == "gap":
        cls = target["Service"]
        original = cls.drive

        def drive(self):
            if self.chain.height == 3:
                # Reconcile the second grant before pausing delivery of transfers.
                with self.pool._connect() as db:
                    cursor = db.execute("SELECT height FROM cursor").fetchone()[0]
                if cursor == 3:
                    if not drain(self):
                        return
                    original(self)
                    if self.chain.height != 5:
                        raise RuntimeError("no 3 to 5 jump")
                    print("Observed 3 -> 5 in one refresh", file=sys.stderr, flush=True)
                    return
            original(self)

        cls.drive = drive
        target["main"]()
    elif mode == "expired":
        # Only the gateway clock advances. The machine and peer clocks are unchanged.
        wall = time.time
        with patch("time.time", new=lambda: wall() + 3700):
            target["main"]()
    else:
        raise ValueError(mode)
