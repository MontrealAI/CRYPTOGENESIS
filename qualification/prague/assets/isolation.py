"""Validate signed transfer isolation without submitting any packets."""
from pathlib import Path
import json
import sys

from cryptogenesis.ledger import LedgerError, block_id
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet import read_json
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader


def refuse(chain, packets, reason):
    before = state_head(chain)
    try:
        chain.prepare_block(packets)
    except LedgerError as error:
        if str(error) != reason:
            raise
    else:
        raise ValueError(f"expected rejection for {reason}")
    if state_head(chain) != before:
        raise ValueError("proposal rejection changed the certified state")


def check(pin_path, foreign):
    pin = read_json(pin_path)
    root = Path("native")
    seals = seal_reader(root / "seals")
    history = NativeHistory(read_json(root / "genesis.json"), pin["chain_id"], seals)
    try:
        step, = [s for s in read_json(root / "report.json")["steps"] if s["label"] == "transfer"]
        height = step["height"]
        body = seals(height)["native_block"]["body"]
        packet, = body["transactions"]
        txid = transaction_id(packet)
        if txid != step["id"] or packet["body"]["payload"]["input"]["data"][:8] != "a9059cbb":
            raise ValueError("missing signed ERC-20 transfer")
        before, _ = history.advance(height - 1, body["parent_hash"])
        other, = seal_reader(foreign / "seals")(3)["native_block"]["body"]["transactions"]
        refuse(before, [other], "transaction belongs to another chain")
        refuse(before, [{"body": packet["body"]}], "transaction envelope has missing or unexpected fields")
        refuse(before, [packet, packet], "a batch requires one transaction kind and distinct senders")
        after, _ = history.advance(height, block_id(body))
        refuse(after, [packet], "transaction has expired")
        receipt = after.state["compute"]["receipts"][txid]
        final, _ = history.advance(pin["height"], pin["block_id"])
        if state_head(final) != pin or final.state["compute"]["receipts"][txid] != receipt:
            raise ValueError("receipt recovery or terminal pin mismatch")
        return {"transfer": txid, "rejections": 4, "recovered_height": receipt["height"]}
    finally:
        history.close()


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1]), Path(sys.argv[2]))))
