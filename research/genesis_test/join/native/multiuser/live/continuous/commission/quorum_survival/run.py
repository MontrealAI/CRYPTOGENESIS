"""Private TEST only. Run from the prepared kit directory."""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

from network import Fourth, Network


def main():
    if not __debug__ or sys.argv[1:2] != ["--disposable-test"] or len(sys.argv) != 3:
        raise SystemExit("Use --disposable-test NEW_OUTPUT with assertions enabled")
    base = Path(__file__).resolve().parent
    out = Path(sys.argv[2]).resolve()
    os.umask(0o077)
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory() as scratch:
        os.chdir(scratch)
        fourth = Fourth()
        try:
            network = Network(fourth)
            print("TEST", network.doc["chain"])
            for _ in range(30):
                h = network.settle(network.lab.pay("sponsor", "recipient", 1))
                print(h, network.lab.current.tip[:18])
            from exercise_loss import trial

            asyncio.run(trial(network, base, Path(scratch), out))
        finally:
            if fourth.process.poll() is None:
                fourth.stop()


if __name__ == "__main__":
    main()
