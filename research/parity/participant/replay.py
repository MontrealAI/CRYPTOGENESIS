"""Keyless direct certificate and balance check for #401's isolated H21 transcript.

Run alongside participants.verify, which also checks round proofs and the exact
contract calls. Both observers use the repository's native execution core.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from cryptogenesis import codec
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def replay(root, pin):
    raw = (root / "pin.json").read_bytes()
    require(sha256(raw).hexdigest() == pin, "unexpected head fingerprint")
    head = codec.loads(raw)
    genesis = codec.loads((root / "genesis.json").read_bytes())
    require(genesis["launch_profile"] == "pq-only-valueless-v1" and "financial_authority" not in genesis
            and "native_asset" not in genesis and len(genesis["validators"]) == len(genesis["governors"]) == 4,
            "wrong fixture")
    chain = Ledger(genesis, OpenSSLCrypto())
    expected = {a: r["balance"] for a, r in genesis["accounts"].items()}
    require(len(expected) == 14 and sum(expected.values()) == 300_260_000, "wrong opening")
    owner, first, second = [f"sponsor-{n}" for n in range(3)]
    actors = [owner] * 4 + [first, second, first, second, owner, first, owner, owner,
                             first, owner, first, owner, first, owner, second]
    credits = {7: (second, 7), 8: (owner, 5), 21: (first, 3)}
    pq = {"ml-dsa-65", "slh-dsa-sha2-128f"}
    ids, reverted, escrow, failed_fees = [], [], 0, 0
    for height in range(1, 22):
        seal = codec.loads((root / "seals" / f"{height:08d}.json").read_bytes())
        block = seal["native_block"]
        cert = block["certificate"]
        require(len(cert) == 3 and all(set(s) == pq for s in cert.values()), "certificate suites")
        chain.commit(block)
        state = chain.state
        packet, = block["body"]["transactions"]
        body = packet["body"]
        if height < 3:
            require(body["kind"] == "admit_capability", "expected capability admission")
        else:
            actor = actors[height - 3]
            require(body["actor"] == actor and body["kind"] == "compute" and
                    set(packet["signatures"]) == pq, "compute authority")
            txid = sha256(codec.canonical(packet)).hexdigest()
            require(txid not in ids, "duplicate packet")
            ids.append(txid)
            receipt = state["compute"]["receipts"][txid]
            fee = body["payload"]["fee"]
            require(receipt["fee"] == fee > 0 and receipt["height"] == height, "fee or height")
            if receipt["status"] == "reverted":
                reverted.append(height)
                failed_fees += fee
            else:
                require(receipt["status"] == "committed", "unexpected execution")
            deposit = 20 if height in (3, 4) else 0
            expected[actor] -= fee + deposit
            expected["collector"] += fee
            escrow += deposit
            if height in credits:
                recipient, value = credits[height]
                expected[recipient] += value
                escrow -= value
        compute = state["compute"]
        require({a: record["balance"] for a, record in state["accounts"].items()} == expected
                and not compute["contracts"] and not compute["jobs"]
                and sum(x["balance"] for x in compute.get("evm", {}).values()) == escrow
                and sum(expected.values()) + escrow == 300_260_000, f"accounting H{height}")
    require(reverted == [9, 10, 17, 19] and head == {"height": chain.height, "chain_id": chain.chain_id,
            "block_id": chain.tip, "state_root": chain.state_commitment()}, "outcome or head")
    return {"pin_sha256": pin, "certified": chain.height, "receipts": len(ids), "reverted": reverted,
            "units": 300_260_000, "escrow_remaining": escrow, "fees": expected["collector"],
            "reverted_fees": failed_fees, "height_7_transaction_id": ids[4]}


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1]), sys.argv[2]), indent=2))
