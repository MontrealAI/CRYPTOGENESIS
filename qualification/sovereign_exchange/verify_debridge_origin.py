from argparse import ArgumentParser
import json
from pathlib import Path

from eth_hash.auto import keccak

from qualification.sovereign_exchange.lineage import ETHEREUM_PROOF, INTERIM, MINT, PROXY_SLOTS, rpc, verify_account
from qualification.sovereign_exchange.verify_agialpha_beacon import (
    GETH_SHA256, address, analyze_call, bytes_from_hex,
    isolated_geth, storage_address, storage_value, word,
)


GATE = "0x43de2d77bf8027e25dbd179b491e8d64f38398aa"


def fetch(method, parameters):
    failures = []
    for endpoint in reversed(ETHEREUM_PROOF):
        try:
            return rpc(endpoint, method, parameters)
        except (OSError, ValueError) as error:
            failures.append(str(error))
    raise ValueError(failures)


def account(block, root, contract, slots):
    proof = fetch("eth_getProof", (contract, slots, block))
    runtime = fetch("eth_getCode", (contract, block))
    validate_code(root, contract, proof, runtime)
    return {"proof": proof, "runtime": runtime}


def validate_code(root, contract, proof, runtime):
    assert verify_account(root, contract, proof) == keccak(bytes_from_hex(runtime))


def base58(raw):
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    number, encoded = int.from_bytes(raw, "big"), ""
    while number:
        number, remainder = divmod(number, 58)
        encoded = alphabet[remainder] + encoded
    leading_zeros = len(raw) - len(raw.lstrip(b"\0"))
    return "1" * leading_zeros + encoded


def origin(port, anchor, observed, record, capture):
    block, root = anchor["number"], anchor["stateRoot"]
    init_slots = [PROXY_SLOTS[name] for name in ("admin", "implementation")]
    if capture:
        record["proxy"] = account(block, root, GATE, init_slots)
    proxy = record["proxy"]
    validate_code(root, GATE, proxy["proof"], proxy["runtime"])
    implementation = storage_address(proxy["proof"], PROXY_SLOTS["implementation"])
    if capture:
        record["logic"] = account(block, root, implementation, [])
    logic = record["logic"]
    validate_code(root, implementation, logic["proof"], logic["runtime"])

    storage = {slot: word(storage_value(proxy["proof"], slot)) for slot in init_slots}
    state = {GATE: {"code": proxy["runtime"], "state": storage}, implementation: {"code": logic["runtime"]}}
    data = keccak(b"getNativeInfo(address)")[:4] + bytes_from_hex(INTERIM).rjust(32, b"\0")
    call = {"from": address(42), "to": GATE, "gas": "0x30d40", "data": "0x" + data.hex()}
    excluded = {"SSTORE", "CALL", "CALLCODE", "STATICCALL", "CREATE", "CREATE2", "SELFDESTRUCT",
                "BLOCKHASH", "NUMBER", "TIMESTAMP", "CHAINID", "PREVRANDAO", "BASEFEE", "BALANCE"}

    for index in range(5):
        returned, reads, targets, opcodes = analyze_call(port, call, state)
        assert targets == {implementation} and not opcodes & excluded
        missing = sorted(reads - storage.keys())
        if not missing:
            assert not capture or len(record["storage_witnesses"]) == index
            break
        if capture:
            record["storage_witnesses"].append(fetch("eth_getProof", (GATE, missing, block)))
        witness = record["storage_witnesses"][index]
        assert verify_account(root, GATE, witness) == keccak(bytes_from_hex(proxy["runtime"]))
        assert {int(row["key"], 16) for row in witness["storageProof"]} == {int(slot, 16) for slot in missing}
        storage.update({slot: word(storage_value(witness, slot)) for slot in missing})
    else:
        raise RuntimeError("The gateway getter exceeded the bounded storage witness rounds")

    expected = set(value for value in observed["rpc_outcomes"].values() if value.startswith("0x"))
    raw = bytes_from_hex(returned)
    assert expected == {"0x" + raw.hex()} and len(raw) == 128
    chain, offset, size = (int.from_bytes(raw[start:start + 32], "big") for start in (0, 32, 64))
    assert chain == 7565164 and offset == 64 and size == 32
    mint = base58(raw[96:128])
    assert mint == MINT == observed["source_mint"]
    return {"block_hash": anchor["hash"], "state_root": root, "geth_sha256": GETH_SHA256,
            "gate": GATE, "interim_token": INTERIM, "gateway_logic": implementation,
            "source_chain_identifier": chain, "source_mint": mint,
            "verified_slots": sorted(reads), "witness_rounds": index, "output": "0x" + raw.hex()}


def main():
    parser = ArgumentParser()
    parser.add_argument("observed_getter", type=Path)
    parser.add_argument("witness", type=Path)
    parser.add_argument("geth", type=Path)
    parser.add_argument("--block-hash", required=True)
    parser.add_argument("--state-root", required=True)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    observed = json.loads(args.observed_getter.read_bytes())
    anchor = observed["anchor"]
    assert anchor["hash"] == args.block_hash and anchor["stateRoot"] == args.state_root
    assert observed["gate"] == GATE and observed["interim_token"] == INTERIM
    record = {"storage_witnesses": []} if args.capture else json.loads(args.witness.read_bytes())
    with isolated_geth(args.geth) as port:
        result = origin(port, anchor, observed, record, args.capture)
    if args.capture:
        with args.witness.open("x") as output:
            json.dump({**record, "result": result}, output, indent=2, sort_keys=True)
            output.write("\n")
    else:
        assert result == record["result"]
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
