"""Use separate, keyless-restorable localhost Geth Prague fixture datastores."""

from contextlib import closing, contextmanager
import json
from pathlib import Path
import re
import socket
import subprocess
from time import monotonic, sleep
from urllib.request import ProxyHandler, Request, build_opener

from coincurve import PrivateKey
from eth_hash.auto import keccak
from ethereum_rlp import rlp


CHAIN_ID = 1337
DATA_LIMIT_BYTES = 96 * 1024 * 1024


class RPCError(RuntimeError):
    def __init__(self, method, error):
        super().__init__(f"{method}: {error['message']}")
        self.error = error


def bounded(path):
    total = sum(item.stat().st_blocks * 512 for item in path.rglob("*") if item.is_file())
    if total > DATA_LIMIT_BYTES:
        raise RuntimeError(f"OpenZeppelin fixture datastore passed its {DATA_LIMIT_BYTES}-byte bound")
    return total


def arguments(binary, data):
    return [str(binary), "--datadir", str(data), "--db.engine", "leveldb", "--cache", "64"]


def fixture_genesis(binary, data, output, roles, system_alloc):
    keys = {role: PrivateKey() for role in roles}
    addresses = {role: "0x" + keccak(key.public_key.format(compressed=False)[1:])[-20:].hex()
                 for role, key in keys.items()}
    password = data.parent / "temporary-dev-password"
    password.touch(mode=0o600, exist_ok=False)
    try:
        password.write_text("\n", encoding="ascii")
        result = subprocess.run([*arguments(binary, data), "account", "new", "--password", str(password)],
                                text=True, capture_output=True, check=True, timeout=25)
    finally:
        password.unlink()
    miner = re.search(r"Public address of the key: *(0x[0-9a-fA-F]{40})", result.stdout + result.stderr)
    if not miner:
        raise ValueError("Geth did not report the disposable dev miner address")
    config = {name + "Block": 0 for name in (
        "homestead", "eip150", "eip155", "eip158", "byzantium", "constantinople",
        "petersburg", "istanbul", "muirGlacier", "berlin", "london", "arrowGlacier", "grayGlacier",
    )}
    config.update(chainId=CHAIN_ID, terminalTotalDifficulty=0, shanghaiTime=0, cancunTime=0, pragueTime=0,
                  eip170Block=0, depositContractAddress="0x" + "00" * 20,
                  blobSchedule={"cancun": {"target": 3, "max": 6, "baseFeeUpdateFraction": 3338477},
                                "prague": {"target": 6, "max": 9, "baseFeeUpdateFraction": 5007716}})
    accounts = {address.lower(): {"balance": hex(10**24)} for address in (*addresses.values(), miner[1])}
    genesis = {"config": config, "gasLimit": "0xaf79e0", "baseFeePerGas": "0x3b9aca00", "difficulty": "0x0",
               "alloc": system_alloc | accounts}
    genesis_path = output / "geth-genesis.json"
    genesis_path.write_text(json.dumps(genesis, sort_keys=True, indent=2) + "\n", encoding="ascii")
    return keys, addresses, genesis_path


def run_cli(binary, data, log_path, *command):
    with log_path.open("ab") as log:
        subprocess.run([*arguments(binary, data), *map(str, command)],
                       stdout=log, stderr=log, timeout=55, check=True)
    bounded(data.parent)


@contextmanager
def rpc_node(binary, data, log_path, developer):
    with closing(socket.socket()) as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    opener = build_opener(ProxyHandler({}))

    def rpc(method, *params):
        payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        with opener.open(Request(url, payload, {"Content-Type": "application/json"}), timeout=8) as response:
            result = json.load(response)
        if "error" in result:
            raise RPCError(method, result["error"])
        return result["result"]

    flags = ["--dev", "--dev.period", "0"] if developer else ["--networkid", str(CHAIN_ID)]
    command = [*arguments(binary, data), *flags, "--http", "--http.addr", "127.0.0.1",
               "--http.port", str(port), "--http.api", "eth,net,web3", "--authrpc.addr", "127.0.0.1",
               "--authrpc.port", "0", "--ipcdisable", "--nodiscover", "--port", "0", "--maxpeers", "0",
               "--datadir.minfreedisk", "128"]
    with log_path.open("ab") as log:
        child = subprocess.Popen(command, stdout=log, stderr=log)
        try:
            deadline = monotonic() + 25
            while child.poll() is None:
                try:
                    if int(rpc("eth_chainId"), 16) == CHAIN_ID:
                        break
                except OSError:
                    pass
                if monotonic() >= deadline:
                    raise TimeoutError("Geth localhost readiness")
                sleep(0.05)
            else:
                raise RuntimeError("Geth exited before localhost readiness")
            yield rpc
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


def integer(number):
    return number.to_bytes((number.bit_length() + 7) // 8, "big")


def submit(rpc, sender, key, to, calldata, gas):
    nonce = int(rpc("eth_getTransactionCount", sender, "latest"), 16)
    price = int(rpc("eth_gasPrice"), 16)
    fields = [integer(nonce), integer(price), integer(gas), bytes.fromhex(to[2:]) if to else b"",
              b"", bytes.fromhex(calldata)]
    signed = key.sign_recoverable(keccak(rlp.encode(fields + [integer(CHAIN_ID), b"", b""])), hasher=None)
    raw = rlp.encode(fields + [integer(2 * CHAIN_ID + 35 + signed[64]),
                               signed[:32].lstrip(b"\x00"), signed[32:64].lstrip(b"\x00")])
    identity = rpc("eth_sendRawTransaction", "0x" + raw.hex())
    assert identity == "0x" + keccak(raw).hex()
    deadline = monotonic() + 20
    while monotonic() < deadline:
        try:
            receipt = rpc("eth_getTransactionReceipt", identity)
        except RPCError as error:
            if "transaction indexing is in progress" not in str(error):
                raise
            receipt = None
        if receipt is not None:
            assert receipt["from"] == sender
            return receipt
        sleep(0.02)
    raise TimeoutError("Geth receipt")
