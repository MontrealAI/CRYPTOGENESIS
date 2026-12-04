"""Reproduce block-object selection over three actual loopback JSON-RPC services."""

from argparse import ArgumentParser
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import socket
from subprocess import Popen, STDOUT, run, TimeoutExpired
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from cryptogenesis.wallet import read_json
from qualification.superiority.foundry import alias, AUTHOR, listener, rpc
from sovereign_compute import prague_rpc


PROGRAM = "0x6001600055600b6011600039600b6000f360005460005260206000f3"
UNKNOWN = "0x" + "dc" * 32
DS = Path(__file__).with_name("checkpoint-selectors.json")


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def result(url, method, *params):
    response = rpc(url, method, *params)
    if "result" not in response:
        raise ValueError(f"{method} refused the registered positive case: {response}")
    return response["result"]


@contextmanager
def reference(binary, kind, evidence):
    with TemporaryDirectory(prefix=f"checkpoint-{kind}-") as state, socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
        reserved.close()
        if kind == "geth":
            flags = ["--dev", "--datadir", state, "--http", "--http.addr", "127.0.0.1", "--http.port", str(port),
                     "--http.api", "eth,net,web3", "--ipcdisable", "--nodiscover", "--maxpeers", "0", "--port", "0",
                     "--nat", "none", "--authrpc.port", "0", "--cache", "64", "--datadir.minfreedisk", "64"]
        else:
            flags = ["--host", "127.0.0.1", "--port", str(port), "--hardfork", "prague", "--silent"]
        url = f"http://127.0.0.1:{port}"
        with evidence.open("wb") as logs:
            process = Popen([str(binary), *flags], stdout=logs, stderr=STDOUT, cwd=state)
            try:
                deadline = monotonic() + 12
                while True:
                    try:
                        result(url, "eth_chainId")
                        break
                    except OSError:
                        if process.poll() is not None or monotonic() >= deadline:
                            raise
                        sleep(0.1)
                yield url
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def exercise(url, height, by_hash, actor, contract, call_data):
    selectors = ("latest", height, {"blockNumber": height}, {"blockHash": by_hash},
                 {"blockHash": by_hash, "requireCanonical": False}, {"blockHash": by_hash, "requireCanonical": True})
    requests = {"eth_getBalance": [actor], "eth_getStorageAt": [contract, "0x0"],
                "eth_getTransactionCount": [actor], "eth_getCode": [contract],
                "eth_call": [{"from": actor, "to": contract, "data": call_data, "gas": "0x30d40"}]}
    return {method: {"params_before_selector": params,
                     "readbacks": [{"selector": selector, "response": rpc(url, method, *params, selector)}
                                   for selector in selectors]}
            for method, params in requests.items()}


def matched(rows):
    return all("result" in record["readbacks"][0]["response"]
               and all("result" in row["response"]
                       and row["response"]["result"] == record["readbacks"][0]["response"]["result"]
                       for row in record["readbacks"])
               for record in rows.values())


def ethereum(url):
    actor = result(url, "eth_accounts")[0]
    tx = result(url, "eth_sendTransaction", {"from": actor, "data": PROGRAM, "gas": "0x30d40"})
    receipt_probes = []
    for _ in range(40):
        response = rpc(url, "eth_getTransactionReceipt", tx)
        receipt_probes.append(response)
        error = response.get("error")
        if error and error != {"code": -32000, "message": "transaction indexing is in progress"}:
            raise ValueError(f"The reference failed to retrieve the deployment receipt: {response}")
        receipt = response.get("result")
        if receipt:
            break
        sleep(0.1)
    else:
        raise ValueError("reference deployment was not mined")
    if receipt["status"] != "0x1":
        raise ValueError("reference did not successfully deploy the registered contract")
    block = result(url, "eth_getBlockByNumber", "latest", False)
    rows = exercise(url, block["number"], block["hash"], actor, receipt["contractAddress"], "0x")
    negative = rpc(url, "eth_getCode", receipt["contractAddress"], {"blockHash": UNKNOWN, "requireCanonical": True})
    return {"rows": rows, "unknown_block": negative, "deployment": receipt, "receipt_probes": receipt_probes,
            "client": result(url, "web3_clientVersion"),
            "pass": matched(rows) and "error" in negative}


def native(history, pin, cast):
    genesis = read_json(history / "genesis.json")
    view = prague_rpc.load_view(genesis, history / "seals", pin)
    target = "0x" + read_json(history / "checkpoints.json")["vault"]
    actor = "0x" + alias(view.chain, AUTHOR)
    calldata = "0xfc7e286d" + actor[2:].rjust(64, "0")
    with listener(prague_rpc, view) as (url, _):
        checkpoint = result(url, "sovereign_getCheckpoint")
        current = checkpoint["projectedBlockHash"]
        past = next(key for key, height in view.events.hashes.items() if height == pin["height"] - 1)
        rows = exercise(url, hex(pin["height"]), current, actor, target, calldata)
        controls = {
            "other-height": ("eth_getCode", [target, "0x2b"], -32001),
            "historical-log-hash-outside-state-view": ("eth_getCode", [target, {"blockHash": past}], -32001),
            "unknown-hash": ("eth_getCode", [target, {"blockHash": UNKNOWN}], -32001),
            "unknown-hash+canonical-true": ("eth_getCode", [target, {"blockHash": UNKNOWN, "requireCanonical": True}], -32001),
            "malformed-hash": ("eth_getCode", [target, {"blockHash": "0x00"}], -32602),
            "combined-selectors": ("eth_getCode", [target, {"blockHash": current, "blockNumber": "0x2c"}], -32602),
            "blockNumber+canonical": ("eth_getCode", [target, {"blockNumber": "0x2c", "requireCanonical": True}], -32602),
            "nonboolean-canonical": ("eth_getCode", [target, {"blockHash": current, "requireCanonical": 1}], -32602),
            "unknown-field": ("eth_getCode", [target, {"blockHash": current, "extra": False}], -32602),
            "safe": ("eth_getCode", [target, "safe"], -32602),
            "finalized": ("eth_getCode", [target, "finalized"], -32602),
            "eth_getProof": ("eth_getProof", [target, [], "latest"], -32601),
            "eth_sendRawTransaction": ("eth_sendRawTransaction", ["0x"], -32601),
        }
        verdicts = {name: {"expected": code, "response": rpc(url, method, *params)}
                    for name, (method, params, code) in controls.items()}
        changed = dict(pin, state_root="wrong-retained-root")
        try:
            prague_rpc.load_view(genesis, history / "seals", changed, event_blocks=1)
            refused_pin = False
        except ValueError as failure:
            refused_pin = str(failure) == "certified history differs from the retained state root"
        cast_args = [str(cast), "rpc", "eth_getCode", "--raw",
                     json.dumps([target, {"blockHash": current, "requireCanonical": True}]), "--rpc-url", url]
        read = run(cast_args, text=True, capture_output=True, timeout=15, check=False)
        if read.returncode == 0:
            cast_matches = json.loads(read.stdout) == rows["eth_getCode"]["readbacks"][0]["response"].get("result")
        else:
            cast_matches = False
        unchanged = (result(url, "sovereign_getCheckpoint") == checkpoint
                     and view.chain.state_commitment() == pin["state_root"])
    valid = (matched(rows) and checkpoint["native"] == pin and view.events.hashes.get(current) == pin["height"]
             and unchanged and refused_pin and cast_matches
             and all(v["response"].get("error", {}).get("code") == v["expected"] for v in verdicts.values()))
    return {"rows": rows, "checkpoint": checkpoint, "checkpoint_unchanged": unchanged,
            "refusals": verdicts, "checkpoint_mismatch_refused": refused_pin,
            "foundry_hash_read_matches": cast_matches, "foundry_exit": read.returncode,
            "foundry_error": read.stderr.replace(url, "LOOPBACK"), "pass": valid}


def main():
    cli = ArgumentParser(description=__doc__)
    for name in ("history", "pin", "geth", "anvil", "cast", "out"):
        cli.add_argument("--" + name, required=True, type=Path)
    args = cli.parse_args()
    pin = read_json(args.pin)
    registration = read_json(DS)
    if pin.get("height") != registration["native_public_height"] or pin.get("state_root") != registration["native_state_root"]:
        raise ValueError("provide the independently retained registered height 44 pin")
    args.out.mkdir()
    report = {"contract_sha256": sha256(DS.read_bytes()).hexdigest(),
              "binary_sha256": {name: sha256(getattr(args, name).read_bytes()).hexdigest()
                                for name in ("geth", "anvil", "cast")}}
    for kind in ("geth", "anvil"):
        with reference(getattr(args, kind).resolve(), kind, args.out / f"{kind}.log") as url:
            report[kind] = ethereum(url)
        write(args.out / f"{kind}.json", report[kind])
    report["native"] = native(args.history, pin, args.cast.resolve())
    report["pass"] = all(report[kind]["pass"] for kind in ("geth", "anvil", "native"))
    write(args.out / "report.json", report)
    print("PASS" if report["pass"] else "NO-GO")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
