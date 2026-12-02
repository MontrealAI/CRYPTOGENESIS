"""Finalize and replay a transfer on four independently launched ELF validators."""
import argparse
from contextlib import ExitStack, closing
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time

from cryptogenesis import archive, multihost, operations, wallet
from cryptogenesis.network import Coordinator, initialize, request


def exercise(binary):
    binary = binary.resolve(strict=True)
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as network:
        root = Path(tmp)
        coordinator = root / "local"
        initialize(coordinator, pq_only=True)
        roles = sorted(wallet.read_json(coordinator / "genesis.json")["validators"])
        endpoints = {}
        with ExitStack() as reservations:
            for role in roles:
                sock = reservations.enter_context(closing(socket.socket()))
                sock.bind(("127.0.0.1", 0))
                endpoints[role] = f"http://127.0.0.1:{sock.getsockname()[1]}"
        wallet.write_json(coordinator / "endpoints.json", endpoints)
        for role in roles:
            child = subprocess.Popen([str(binary), "node", "--directory", str(coordinator), "--validator", role,
                                      "--port", endpoints[role].rsplit(":", 1)[1]], cwd=tmp)
            network.callback(multihost._stop, child)
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline and child.poll() is None:
                try:
                    if request(endpoints[role], "/state")["validator"] == role:
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(.08)
            else:
                raise RuntimeError(f"ELF validator {role} failed to start")
        receipt = operations.transfer(coordinator, "alice", "bob", 11)
        ledger, blocks = Coordinator(coordinator).snapshot()
        path = root / "ledger.jsonl"
        archive.write_archive(path, ledger.genesis, blocks)
        replay = archive.verify_archive(path, expected_chain_id=ledger.chain_id, expected_tip=ledger.tip)
        balances = {name: row["balance"] for name, row in replay.state["accounts"].items()}
        if receipt["committed_nodes"] != roles or replay.height != 1 or balances != {"alice": 989, "bob": 11}:
            raise RuntimeError("ELF validators did not certify and install the expected transfer")
        return {"passed": True, "validator_processes": len(roles), "certificate_signers": receipt["certificate_validators"],
                "height": replay.height, "tip": replay.tip, "balances": balances}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validator", required=True, type=Path)
    print(json.dumps(exercise(parser.parse_args().validator), indent=2))
