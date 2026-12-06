from argparse import ArgumentParser
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import socket
from subprocess import DEVNULL, Popen, TimeoutExpired, run
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.request import Request, urlopen

from eth_hash.auto import keccak
import rlp
from trie import HexaryTrie

from qualification.sovereign_exchange.lineage import ETHEREUM_PROOF, PROXY_SLOTS, rpc, verify_account


COMPILER_SHA256 = "003d75383e45212f9812d0b6add90329fd3b239e6c378d2882f61f9345896d99"
GETH_SHA256 = "0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2"
SOURCE_RESPONSE_SHA256 = "c7f37bd39a6002b710a9eaff9f7ca105836d39746f202b389c5944f5dfdecd7b"
BLOCK_HASH = "0xe5362b6e0d521ed93b7980d8b7a07503935256d66883dedee3e48070605a50a8"
STATE_ROOT = "0xead65ed78205efeb0bd1bffeab81084f05e6822368ad237e000ac07818e9e45f"


def read(path):
    return json.loads(path.read_bytes())


def bytes_from_hex(value):
    return bytes.fromhex(value.removeprefix("0x"))


def address(number):
    return f"0x{number:040x}"


def word(number):
    return f"0x{number:064x}"


def source_code_layout(metadata, compiler, logic_address):
    assert sha256(compiler.read_bytes()).hexdigest() == COMPILER_SHA256
    name, path = metadata["name"], metadata["file_path"]
    assert metadata["compiler_version"] == "0.8.7+commit.e28d00a7"
    sources = {page["file_path"]: {"content": page["source_code"]}
               for page in [metadata, *metadata["additional_sources"]]}
    settings = dict(metadata["compiler_settings"])
    settings["outputSelection"] = {path: {name: ["storageLayout", "evm.deployedBytecode"]}}
    request = {"language": "Solidity", "sources": sources, "settings": settings}
    raw = json.dumps(request, sort_keys=True).encode()
    output = run([str(compiler.resolve()), "--standard-json"], input=raw, check=True,
                 capture_output=True, timeout=30)
    compiled = json.loads(output.stdout)["contracts"][path][name]
    runtime = compiled["evm"]["deployedBytecode"]
    build = bytearray.fromhex(runtime["object"])
    deployed = bytes_from_hex(metadata["deployed_bytecode"])
    assert len(build) == len(deployed) and not runtime["linkReferences"]

    immutable_value = bytes_from_hex(logic_address).rjust(32, b"\0")
    for refs in runtime["immutableReferences"].values():
        for ref in refs:
            offset, length = ref["start"], ref["length"]
            end = offset + length
            assert length == 32 and deployed[offset:end] == immutable_value
            build[offset:end] = immutable_value

    expected_prefix = bytes_from_hex("a2646970667358221220")
    expected_suffix = bytes_from_hex("64736f6c63430008070033")
    trailer_size = len(expected_prefix) + 32 + len(expected_suffix)
    for candidate in (build, deployed):
        assert candidate[-trailer_size:].startswith(expected_prefix)
        assert candidate.endswith(expected_suffix)
    assert build[:-trailer_size] == deployed[:-trailer_size]
    layout = {row["label"]: (int(row["slot"]), row["offset"], row["type"])
              for row in compiled["storageLayout"]["storage"]}
    labels = {"implementation": "tokenImplementation", "gate": "debridgeAddress"}
    slots = {}
    for key, label in labels.items():
        index, offset, value_type = layout[label]
        assert offset == 0 and value_type == "t_address"
        slots[key] = word(index)
    return deployed, slots, {"compiler_input_sha256": sha256(raw).hexdigest(),
                             "compiler_sha256": COMPILER_SHA256,
                             "executable_sha256": sha256(deployed[:-trailer_size]).hexdigest(),
                             "authentic_runtime_bytes": len(deployed), "metadata_trailer_bytes": trailer_size}


def storage_value(witness, key):
    (entry,) = (row for row in witness["storageProof"] if int(row["key"], 16) == int(key, 16))
    nodes = tuple(rlp.decode(bytes_from_hex(node)) for node in entry["proof"])
    root = bytes_from_hex(witness["storageHash"])
    encoded = HexaryTrie.get_from_proof(root, keccak(bytes_from_hex(key)), nodes)
    result = int.from_bytes(rlp.decode(encoded), "big") if encoded else 0
    assert result == int(entry["value"], 16)
    return result


def storage_address(witness, key):
    result = storage_value(witness, key)
    assert result < 2 ** 160
    return address(result)


def capture(anchor, beacon, logic, slots):
    failures = []
    for provider in reversed(ETHEREUM_PROOF):
        try:
            state = rpc(provider, "eth_getProof", (beacon, list(slots.values()), anchor["number"]))
            logic_account = rpc(provider, "eth_getProof", (logic, [], anchor["number"]))
            runtime = rpc(provider, "eth_getCode", (beacon, anchor["number"]))
            return {"beacon_storage": state, "deployer_account": logic_account,
                    "proxy_runtime": runtime, "proof_provider": provider, "failed_providers": failures}
        except (OSError, ValueError) as error:
            failures.append(str(error))
    raise ValueError(failures)


def local_rpc(port, method, params=()):
    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    body = json.dumps(request).encode()
    req = Request(f"http://127.0.0.1:{port}", data=body, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=4) as response:
        answer = json.load(response)
    if "error" in answer:
        raise ValueError(answer["error"])
    return answer["result"]


@contextmanager
def isolated_geth(geth):
    assert sha256(geth.read_bytes()).hexdigest() == GETH_SHA256
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with TemporaryDirectory(prefix="beacon-readback-") as workspace:
        cmd = [str(geth.resolve()), "--dev", "--datadir", workspace, "--http", "--http.addr", "127.0.0.1",
               "--http.port", str(port), "--http.api", "eth,debug", "--ipcdisable", "--nodiscover",
               "--maxpeers", "0", "--verbosity", "0"]
        runner = Popen(cmd, stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL)
        try:
            deadline = monotonic() + 12
            while monotonic() < deadline and runner.poll() is None:
                try:
                    chain = local_rpc(port, "eth_chainId")
                except OSError:
                    sleep(0.1)
                else:
                    assert int(chain, 16) == 1337
                    break
            else:
                raise RuntimeError("The isolated Geth process did not become ready")
            yield port
        finally:
            if runner.poll() is None:
                runner.terminate()
                try:
                    runner.wait(timeout=8)
                except TimeoutExpired:
                    runner.kill()
                    runner.wait(timeout=4)


def analyze_call(port, call, state):
    trace_config = {"stateOverrides": state, "disableStorage": True, "enableMemory": False}
    trace = local_rpc(port, "debug_traceCall", (call, "latest", trace_config))
    assert not trace["failed"]
    reads = {word(int(step["stack"][-1], 16)) for step in trace["structLogs"] if step["op"] == "SLOAD"}
    targets = {address(int(step["stack"][-2], 16)) for step in trace["structLogs"] if step["op"] == "DELEGATECALL"}
    return trace["returnValue"], reads, targets, {step["op"] for step in trace["structLogs"]}


def execute_getters(geth, recorded, result, code):
    auth_slots = {key: PROXY_SLOTS[key] for key in ("implementation", "admin")}
    storage = {auth_slots["implementation"]: word(int(result["erc1967_logic"], 16)),
               auth_slots["admin"]: word(int(result["erc1967_admin"], 16))}
    for name, slot in result["slots"].items():
        storage[slot] = word(int(result["verified_values"][name], 16))
    state = {result["proxy"]: {"code": recorded["proxy_runtime"], "state": storage},
             result["erc1967_logic"]: {"code": "0x" + code.hex()}}
    functions = {"implementation": b"implementation()", "gate": b"debridgeAddress()"}
    observed = {}
    with isolated_geth(geth) as port:
        for name, signature in functions.items():
            call = {"from": address(42), "to": result["proxy"], "gas": "0x30d40",
                    "data": "0x" + keccak(signature)[:4].hex()}
            output = local_rpc(port, "eth_call", (call, "latest", state))
            expected = result["verified_values"][name]
            assert output == word(int(expected, 16))
            returned, reads, targets, _ = analyze_call(port, call, state)
            assert int(returned, 16) == int(expected, 16)
            assert reads == {*auth_slots.values(), result["slots"][name]}
            assert targets == {result["erc1967_logic"]}
            observed[name] = {"output": output, "storage_reads": sorted(reads), "delegate_target": next(iter(targets))}
    return {"geth_sha256": GETH_SHA256, "getters": observed}


def main():
    parser = ArgumentParser()
    parser.add_argument("existing_anchor", type=Path)
    parser.add_argument("blockscout_source", type=Path)
    parser.add_argument("compiler", type=Path)
    parser.add_argument("record", type=Path)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--geth", type=Path)
    args = parser.parse_args()
    assert sha256(args.blockscout_source.read_bytes()).hexdigest() == SOURCE_RESPONSE_SHA256
    existing, metadata = read(args.existing_anchor), read(args.blockscout_source)
    anchor = existing["anchor"]
    root = anchor["stateRoot"]
    assert anchor["hash"] == BLOCK_HASH and root == STATE_ROOT
    proxy = existing["observations"]["beacon"]
    logic = storage_address(proxy["proof"], PROXY_SLOTS["implementation"])
    admin = storage_address(proxy["proof"], PROXY_SLOTS["admin"])
    verify_account(root, proxy["address"], proxy["proof"])
    code, slots, provenance = source_code_layout(metadata, args.compiler, logic)
    record = (capture(anchor, proxy["address"], logic, slots)
              if args.capture else read(args.record))
    proxy_code = verify_account(root, proxy["address"], record["beacon_storage"])
    assert proxy_code == keccak(bytes_from_hex(record["proxy_runtime"]))
    assert verify_account(root, logic, record["deployer_account"]) == keccak(code)
    values = {name: storage_address(record["beacon_storage"], slot) for name, slot in slots.items()}
    assert values["implementation"] == existing["interim_implementation_matching_view"]
    result = {"anchor": anchor, "proxy": proxy["address"], "erc1967_admin": admin,
              "erc1967_logic": logic, "slots": slots, "verified_values": values,
              "source_response_sha256": sha256(args.blockscout_source.read_bytes()).hexdigest(),
              "logic_bytecode_keccak256": "0x" + keccak(code).hex(), **provenance}
    if args.capture:
        with args.record.open("x") as output:
            json.dump({**record, "result": result}, output, indent=2, sort_keys=True)
            output.write("\n")
    else:
        assert result == record["result"]
    if args.geth:
        result["execution"] = execute_getters(args.geth, record, result, code)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
