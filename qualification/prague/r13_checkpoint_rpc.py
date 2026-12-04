"""Reproduce the retained R13 Manager readback over a local JSON-RPC endpoint."""

from argparse import ArgumentParser
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
from threading import Thread
from urllib.request import Request, urlopen

from cryptogenesis.evm_storage_tree import LEAF_KIND
from cryptogenesis.wallet import read_json
from qualification.checkpoint_sync import state_head
from sovereign_compute import evm, native_sdk, prague_rpc, prague_state_intent


@contextmanager
def endpoint(view):
    with prague_rpc.LoopbackRPC(0, view) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()


def rpc(url, method, *params):
    request = {"jsonrpc": "2.0", "method": method, "params": list(params), "id": 1}
    with urlopen(Request(url, method="POST", data=json.dumps(request).encode(),
                         headers={"Content-Type": "application/json"}), timeout=10) as response:
        return json.load(response)


def expect(condition, label):
    if not condition:
        raise ValueError("R13 checkpoint readback differs: " + label)


def run(bundle, pin_sha256, cast=None):
    history = bundle / "certified"
    raw_pin = (history / "pins.json").read_bytes()
    expect(sha256(raw_pin).hexdigest() == pin_sha256, "separately retained terminal pin")
    pin = json.loads(raw_pin)
    head = {"chain_id": pin["chain_id"], "height": pin["height"], "block_id": pin["tip"], "state_root": pin["root"]}
    expect(head["height"] == 123, "expected the public h123 Manager checkpoint")
    expected = read_json(history / "reconciliation.json")["terminal"]
    transition = read_json(bundle / "KEY-TRANSITIONS.json")["97"]
    address = "0x" + expected["app_address"]
    token = "0x" + expected["token"]
    actor = "0x" + expected["configured_recipients"]["worker-0"]
    view = prague_rpc.load_view(read_json(history / "genesis.json"), history / "seals", head)
    expect(view.chain.compute_config()["evm"] == prague_state_intent.PROFILE, "governed V5 profile")
    storage = view.records[address[2:]]["storage"]
    expect(len(storage) == expected["record"]["slots"] and storage.root == expected["record"]["storage_root"],
           "retained Manager storage commitment and word count")
    leaf = next(node for _, node in storage.objects() if node["kind"] == LEAF_KIND)
    slot = leaf["slot"]
    proof = native_sdk.storage_proof(view.chain, address[2:], slot)
    expected_word = native_sdk.verify_storage_proof(proof, head["state_root"], address[2:], slot)
    expect(expected_word == leaf["value"], "authenticated storage word")
    transcript = []
    with endpoint(view) as url:
        def query(method, *params):
            response = rpc(url, method, *params)
            transcript.append({"method": method, "params": list(params), "response": response})
            expect(response.get("id") == 1, method + " response identity")
            return response

        descriptor = query("sovereign_getCheckpoint")["result"]
        expect(descriptor["native"] == head, "native checkpoint disclosure")
        selected = {"blockHash": descriptor["projectedBlockHash"], "requireCanonical": True}
        code = query("eth_getCode", address, selected)["result"]
        expect(evm.code_commitment(code[2:]) == expected["record"]["code"], "original Manager bytecode commitment")
        word = query("eth_getStorageAt", address, hex(int(slot, 16)), selected)["result"]
        expect(word == "0x" + expected_word, "bound storage read")
        number = query("eth_getTransactionCount", address, selected)["result"]
        expect(int(number, 16) == expected["record"]["nonce"], "Manager nonce")
        call = {"from": actor, "to": address, "data": "0xd8c9db6e"}
        escrow = query("eth_call", call, selected)["result"]
        expect(int(escrow, 16) == expected["liabilities_micro_units"]["lockedEscrow"], "terminal escrow")
        token_units = query("sov_getTokenBalanceUnits", actor, token, actor, selected)["result"]
        expect(int(token_units["atomic_amount"], 16) == expected["balances_micro_units"]["worker-0"]
               and token_units["asset_decimals"] == 6, "certified worker ERC-20 balance and precision")
        lookup = {"blockHash": prague_rpc.projected_block_hash(transition["tip"])}
        logs = query("eth_getLogs", lookup)["result"]
        receipt = transition["receipt"]
        items = receipt["evm"]["logs"]
        expect(len(logs) == len(items) == 3, "all h97 logs present")
        for index, (entry, native) in enumerate(zip(logs, items)):
            expect(entry == {"address": "0x" + native["address"], "data": "0x" + native["data"],
                             "topics": ["0x" + topic for topic in native["topics"]], "blockHash": lookup["blockHash"],
                             "blockNumber": hex(97), "blockTimestamp": hex(transition["timestamp"]),
                             "logIndex": hex(index), "removed": False, "transactionIndex": "0x0",
                             "transactionHash": "0x" + transition["transaction"]}, "h97 log projection")
        original = query("sovereign_getNativeReceipt", "0x" + transition["transaction"])["result"]
        expect(original["receipt"] == receipt and original["nativeBlockId"] == transition["tip"]
               and original["nativeStateRoot"] == transition["state_root"], "unmodified h97 receipt")
        expect(query("eth_call", call, {"blockNumber": hex(97)})["error"]["code"] == -32001,
               "a historical event selector cannot change the pinned state")
        expect(query("eth_sendRawTransaction", "0x01")["error"]["code"] == -32601, "raw Ethereum submission refused")
        foundry = None
        if cast is not None:
            observed = check_output([str(cast.resolve()), "rpc", "--rpc-url", url, "eth_getLogs", json.dumps(lookup)],
                                    text=True, timeout=15)
            expect(json.loads(observed) == logs, "Foundry event lookup")
            foundry = check_output([str(cast.resolve()), "--version"], text=True, timeout=5).splitlines()[0]
        expect(state_head(view.chain) == head, "read-only commitment preserved")
    return {"status": "PASS_R13_GOVERNED_CHECKPOINT_RPC", "checkpoint": head, "pin_sha256": pin_sha256,
            "confirmed_v5_storage_words": len(storage), "storage_word_proof": proof, "foundry_version": foundry,
            "http_readback": transcript}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--terminal-pin-sha256", required=True)
    parser.add_argument("--cast", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.bundle, args.terminal_pin_sha256, args.cast)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
