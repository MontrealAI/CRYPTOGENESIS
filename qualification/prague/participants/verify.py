"""Replay public certificates and compare the exact expected TEST transcript."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
import sys

from cryptogenesis import ledger, sdk, submission, wallet
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from sovereign_compute import evm, native_sdk, prague
from .run import H, A, B, HERE, policy
from .sdk import Request, address, selector, word


def check(condition, label):
    if not condition:
        raise ValueError(label)


def verify(root, fingerprint):
    raw = (root/"pin.json").read_bytes()
    check(sha256(raw).hexdigest() == fingerprint, "obtain the head digest independently")
    pin = json.loads(raw)
    genesis = wallet.read_json(root/"genesis.json")
    check(pin["height"] == 21 and "financial_authority" not in genesis, "TEST only")
    seals = seal_reader(root/"seals")
    history = NativeHistory(genesis, pin["chain_id"], seals)
    chain = history.ledger
    supply = sdk.native_supply(chain)
    artifacts = json.loads(check_output(["node", HERE/"compile.cjs"]))
    creation = artifacts["Mandate"]["evm"]["bytecode"]["object"]
    register = artifacts["Register"]["evm"]["bytecode"]["object"]
    runtime = artifacts["Register"]["evm"]["deployedBytecode"]["object"]
    human, first, second = [address(chain, n) for n in (H, A, B)]
    events, actual, desks = [], [], []
    try:
        for height in range(1, 22):
            block = seals(height)["native_block"]["body"]
            prior = chain
            chain, _ = history.advance(height, ledger.block_id(block))
            check(sdk.native_supply(chain)["total"] == supply["total"], "supply changed")
            if height <= 2:
                continue
            packet, = block["transactions"]
            body = packet["body"]
            key = submission.transaction_id(packet)
            item = body["payload"]["input"]
            check(set(packet["signatures"]) == set(ledger.PQ_ONLY_ALGORITHMS)
                  and body == prior.transaction("compute", body["actor"], body["payload"], valid_for=1)
                  and item["gas"] == evm.MAX_GAS and item["runtime"] == prague.PROFILE, "wrong authority")
            proof = native_sdk.record_proof(chain, "receipts", key)
            receipt = native_sdk.verify_record_proof(proof, chain.state_commitment(), "receipts", key)
            status = "reverted" if height in (9, 10, 17, 19) else "committed"
            check(receipt["status"] == status and receipt["fee"] == body["payload"]["fee"], "execution")
            if status == "reverted":
                check(chain.state["compute"]["evm"] == prior.state["compute"]["evm"], "failed rollback")
            if height in (3, 4):
                desks.append(receipt["evm"]["address"])
            if height == 12:
                shared, = set(chain.state["compute"]["evm"])-set(prior.state["compute"]["evm"])
                check(chain.state["compute"]["evm"][shared]["code"] == runtime, "register code")
            for actor in (H, A, B):
                credit = {7: (B, 7), 8: (H, 5), 21: (A, 3)}.get(height)
                net = credit[1] if credit and credit[0] == actor else 0
                if actor == body["actor"]:
                    net -= receipt["fee"] + item["value"]
                check(chain.state["accounts"][actor]["balance"] ==
                      prior.state["accounts"][actor]["balance"] + net, "participant accounting")
            events.append({"head": state_head(chain), "id": key, "status": status})
            actual.append((body["actor"], item.get("to"), item["data"], item["value"]))
        x, y = desks
        record, stop = selector("record()"), selector("stop()")

        def use(*args):
            return Request(*args).encode("execute")

        stale = use(3, 3, 0, record)
        expected = [
            (H, None, creation+word(int(first, 16)), 20), (H, None, creation+word(int(second, 16)), 20),
            (H, x, policy(0, second, 7, 2), 0), (H, y, policy(0, human, 5, 1), 0),
            (A, x, use(1, 0, 7), 0), (B, y, use(1, 0, 5), 0),
            (A, x, use(1, 1, 1), 0), (B, x, stop, 0),
            (H, x, policy(1, "0", 0, 1, kind=2, data=register), 0),
            (A, x, use(2, 1, 0, register), 0), (H, shared, record, 0),
            (H, x, policy(2, shared, 0, 2, kind=1, data=record, code=runtime), 0),
            (A, x, use(3, 2, 0, record), 0), (H, x, stop, 0), (A, x, stale, 0),
            (H, x, policy(4, first, 3, 1), 0), (A, x, stale, 0),
            (H, y, policy(1, first, 3, 1), 0), (B, y, use(2, 1, 3), 0)]
        check(actual == expected, "different mandates or operations")
        check(events == wallet.read_json(root/"events.json") and state_head(chain) == pin, "history mismatch")
        for identity in (human, x):
            value = prague.query(chain, H, shared, evm.code_commitment(runtime),
                                 selector("entries(address)")+word(int(identity, 16)))
            check(value["output"] == word(1), "register mismatch")
        return {"certified": chain.height, "receipts": len(events), "reverted": 4, "pin": fingerprint}
    finally:
        history.close()


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]), sys.argv[2])))
