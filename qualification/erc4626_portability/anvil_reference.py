"""Run the registered ERC-4626 workload on the pinned local REVM-backed Anvil."""

from argparse import ArgumentParser
from contextlib import closing, contextmanager
import json
from pathlib import Path
import socket
import subprocess
from time import monotonic, perf_counter_ns, sleep
from urllib.request import ProxyHandler, Request, build_opener

from coincurve import PrivateKey
from eth_hash.auto import keccak

from geth_reference import CHAIN_ID, RPCError, submit
from qualify import Audit, geth_query, hash_file, record, require


ANVIL_SHA256 = "be552088ee93152e2d677bd3041218a3da3b966c6df0b9d77adc31e14b3996cf"
ANVIL_COMMIT = "7c15a1dd0ca75f2b4d6d7961ac55aacbe5cf6378"
FIELDS = ("case", "status", "logs", "quote", "state")


@contextmanager
def anvil_node(binary, log_path):
    require(hash_file(binary) == ANVIL_SHA256, "Anvil executable differs from the pinned release")
    with closing(socket.socket()) as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    opener = build_opener(ProxyHandler({}))

    def rpc(method, *parameters):
        payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": parameters}).encode()
        with opener.open(Request(url, payload, {"Content-Type": "application/json"}), timeout=8) as response:
            result = json.load(response)
        if "error" in result:
            raise RPCError(method, result["error"])
        return result["result"]

    command = [str(binary.resolve()), "--host", "127.0.0.1", "--port", str(port), "--hardfork", "prague",
               "--chain-id", str(CHAIN_ID), "--silent"]
    with log_path.open("xb") as log, subprocess.Popen(command, stdout=log, stderr=log) as node:
        try:
            deadline = monotonic() + 15
            while True:
                require(node.poll() is None, "Anvil exited before local readiness")
                try:
                    require(int(rpc("eth_chainId"), 16) == CHAIN_ID, "Anvil fixture chain changed")
                    break
                except OSError:
                    if monotonic() >= deadline:
                        raise TimeoutError("Anvil did not start")
                    sleep(0.05)
            yield rpc, url
        finally:
            if node.poll() is None:
                node.terminate()
                try:
                    node.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    node.kill()
                    node.wait()


def execute(audit, binary, output, reference):
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    keys = {role: PrivateKey() for role in audit.plan["roles"]}
    addresses = {name: "0x" + keccak(key.public_key.format(compressed=False)[1:])[-20:].hex()
                 for name, key in keys.items()}
    rows = []
    with anvil_node(binary, output / "anvil.log") as (rpc, _):
        for address in addresses.values():
            rpc("anvil_setBalance", address, hex(10**22))
        client = rpc("web3_clientVersion")
        started = perf_counter_ns()
        for case, role, target, signature, args, _status in audit.plan["operations"]:
            def query(name, data):
                return geth_query(rpc, addresses[role], addresses, name, data)

            quote = audit.quote(query, case, addresses)
            calldata = audit.calldata(target, signature, args, addresses)
            create = signature == "deploy"
            response = ""
            if not create:
                try:
                    response = query(target, calldata)
                    require(audit.expected[case]["status"], f"{case} unexpectedly succeeded")
                except RPCError as error:
                    require(not audit.expected[case]["status"], str(error))
                    response = error.error["data"]
            sender = addresses[role]
            before = int(rpc("eth_getBalance", sender, "latest"), 16)
            receipt = submit(rpc, sender, keys[role], None if create else addresses[target], calldata,
                             audit.plan["transaction_gas_limit"])
            status = int(receipt["status"], 16)
            if create:
                require(status == 1, f"{case} failed on Anvil")
                addresses[target] = receipt["contractAddress"]
                audit.validate_runtime(target, rpc("eth_getCode", addresses[target], "latest"), addresses)
            logs = audit.effect(case, status, receipt["logs"], response, addresses)
            fee = int(receipt["gasUsed"], 16) * int(receipt["effectiveGasPrice"], 16)
            require(before - int(rpc("eth_getBalance", sender, "latest"), 16) == fee, "reference fee differs")
            state = audit.read_state(query, case, addresses) if case in audit.plan["observed_state_at"] else None
            rows.append({"case": case, "status": status, "quote": quote, "logs": logs, "state": state,
                         "gas_used": int(receipt["gasUsed"], 16)})
        elapsed = perf_counter_ns() - started
        require("requestsHash" in rpc("eth_getBlockByNumber", "latest", False), "missing Prague commitment field")
    for row, known in zip(rows, reference["matched_effects"], strict=True):
        require(all(row[k] == known[k] for k in FIELDS), f"engine result differs at {row['case']}")
    for row, known in zip(rows, reference["gas_observations"], strict=True):
        require(row["gas_used"] == known["geth_transaction_gas"], f"same-fork gas differs at {row['case']}")
    record(output / "anvil-readback.json", {
        "schema": "sovereign.qualification.erc4626-anvil.v1",
        "client": client, "anvil_commit": ANVIL_COMMIT, "anvil_sha256": ANVIL_SHA256, "fork": "prague",
        "rows": rows, "elapsed_ns": elapsed,
        "scope": "Signed local EVM reference. No native consensus, custody or historical replay claim.",
    })
    print(f"Anvil matched {len(rows)} registered operations and same-fork Geth gas.")


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("compiled", "anvil", "output", "reference"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    execute(Audit(json.loads(args.compiled.read_bytes())), args.anvil, args.output,
            json.loads(args.reference.read_bytes()))


if __name__ == "__main__":
    main()
