"""Separate private short run. Exercise the real timeout when the lost seat is due."""
import os
import sys
import tempfile
import time
from pathlib import Path

import port
from exercise import raw
from network import Fourth, Network
from qualification.distributed_peer import LEADER_WAIT, leader


class Paced(Network):
    def each(self, method, arg):
        if method == "step" and self.lab.current.height == 3:
            peers = [seat.peer for seat in self.seats]
            # Allow the real clocks to expire. Never edit timestamps, flags or rules.
            if all(peer.number == 0 for peer in peers) and not arg:
                assert all(leader(peer.roster, 0, 4) == "seat-d" for peer in peers)
                cutoff = max(peer.started + peer._deadline() for peer in peers)
                time.sleep(max(0, cutoff - time.monotonic()) + 0.02)
            elif any(peer.number > 0 for peer in peers):
                cutoff = max(peer.started + LEADER_WAIT for peer in peers)
                time.sleep(max(0, cutoff - time.monotonic()) + 0.02)
        return super().each(method, arg)


def main():
    if not __debug__ or len(sys.argv) != 3 or sys.argv[1] != "--disposable-test":
        raise SystemExit("Use --disposable-test NEW_OUTPUT")
    os.umask(0o077)
    dest = Path(sys.argv[2]).resolve()
    dest.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory() as scratch:
        os.chdir(scratch)
        child = Fourth()
        try:
            n = Paced(child)
            for _ in range(3):
                n.settle(n.lab.pay("sponsor", "recipient", 1))
            assert child.stop() < 0
            n.fourth = None
            print("seat-d stopped before its first proposal at height 4")
            for _ in range(2):
                n.settle(n.lab.pay("sponsor", "recipient", 1))
            seal = n.doc["seals"][3]
            assert seal["proposal"]["validator"] == "seat-a"
            assert seal["proposal"]["round"] == 1 and len(seal["timeouts"]) == 1
            assert sorted(x["validator"] for x in seal["timeouts"][0]) == [
                "seat-a", "seat-b", "seat-c"
            ]
            result = port.replay(n.doc, False)
            assert result["tip"] == n.lab.current.tip and len(result["rows"]) == 5
            (dest / "history.json").write_bytes(raw(n.doc))
            print("PASS height 4, three timeouts, seat-a in round 1, continued to 5", result["tip"])
        finally:
            if child.process.poll() is None:
                child.stop()


if __name__ == "__main__":
    main()
