"""Run the independently packaged ethers client against the certified loopback view."""

from argparse import ArgumentParser
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from threading import Thread

from cryptogenesis.wallet import read_json, write_json
from sovereign_compute.prague_rpc import LoopbackRPC, load_view


def verify(directory, pins, command):
    read = read_json(pins)
    view = load_view(read_json(directory / "genesis.json"), directory / "seals", read["head"])
    with LoopbackRPC(0, view) as server, TemporaryDirectory(prefix="prague-read-") as folder:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            request = Path(folder) / "expected.json"
            write_json(request, read["rpc"])
            endpoint = f"http://127.0.0.1:{server.server_port}/"
            result = run(["node", str(command.resolve()), str(request), endpoint],
                         check=True, capture_output=True, text=True, timeout=40)
        finally:
            server.shutdown()
            thread.join()
    return result.stdout.strip()


if __name__ == "__main__":
    args = ArgumentParser(description=__doc__)
    args.add_argument("directory", type=Path)
    args.add_argument("--verification", type=Path, required=True)
    args.add_argument("--client", type=Path, default=Path(__file__).with_name("prague") / "toolchain/read.cjs")
    config = args.parse_args()
    print(verify(config.directory, config.verification, config.client))
