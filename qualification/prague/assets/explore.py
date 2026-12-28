"""Launch a temporary verified checkpoint RPC and inspect it using independent clients."""
from pathlib import Path
from subprocess import run
import os
import sys
from threading import Thread

from cryptogenesis.wallet import read_json
from sovereign_compute.prague_rpc import LoopbackRPC, load_view


def main(pin):
    view = load_view(read_json(Path("native/genesis.json")), Path("native/seals"), read_json(pin))
    with LoopbackRPC(0, view) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            endpoint = f"http://127.0.0.1:{server.server_port}/"
            run(["node", "explore.cjs", str(pin), endpoint], check=True, timeout=120)
            if os.environ.get("HARDHAT_READ") == "1":
                run(["node", "hardhat-read.cjs"], env={**os.environ, "SOV_TEST_RPC": endpoint},
                    check=True, timeout=30)
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
