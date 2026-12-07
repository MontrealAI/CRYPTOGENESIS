"""Observe a single exact ERC-20 transfer against independently trusted native checkpoints."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path

from cryptogenesis import codec, ledger, submission, wallet
from qualification.native_history import NativeHistory, seal_reader
from sovereign_compute import evm, prague_state_execution

from .amounts import Amount


TRANSFER = "ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
TRANSFER_CALL = "a9059cbb"
BALANCE = "70a08231"
DECIMALS = "313ce567"
SUPPLY = "18160ddd"
FIELDS = {"chain_id", "before", "after", "transaction", "contract", "contract_code", "actor",
          "sender", "recipient", "decimals", "amount"}


def word(address):
    return evm.hex_bytes(address, 20, exact=20, label="token address").hex().rjust(64, "0")


def query(state, actor, contract, code, calldata):
    result = prague_state_execution.query(state, actor, contract, code, calldata)
    if result["outcome"] != "success":
        raise ValueError("The certified token view could not be read")
    return int.from_bytes(evm.hex_bytes(result["output"], 32, exact=32, label="ERC-20 word"), "big")


def summary(state, claim):
    args = (state, claim["actor"], claim["contract"], claim["contract_code"])
    contract = state._state["compute"]["evm"].get(claim["contract"])
    if not contract or evm.code_commitment(contract["code"]) != claim["contract_code"]:
        raise ValueError("The enrolled token runtime does not match this checkpoint")
    return {
        "sender": query(*args, BALANCE + word(claim["sender"])),
        "recipient": query(*args, BALANCE + word(claim["recipient"])),
        "decimals": query(*args, DECIMALS),
        "supply": query(*args, SUPPLY),
    }


def advance(history, pin):
    ledger._object(pin, {"height", "block_id", "state_root"}, "typed transfer checkpoint")
    state, _ = history.advance(pin["height"], pin["block_id"])
    if state.state_commitment() != pin["state_root"]:
        raise ValueError("The observed native state differs from the enrolled checkpoint")
    return state


def verify(source, claim):
    ledger._object(claim, FIELDS, "typed transfer claim")
    ledger._integer(claim["decimals"], 0, 18, "token decimals")
    ledger._identifier(claim["actor"], "native actor")
    contract = claim["contract"]
    sender = word(claim["sender"])
    recipient = word(claim["recipient"])
    word(contract)
    if sender == recipient or claim["after"]["height"] != claim["before"]["height"] + 1:
        raise ValueError("Select two accounts and adjacent native checkpoints")
    asset_id = codec.digest("sovereign.erc20.quantity-identity.v1", {
        "chain_id": claim["chain_id"], "contract": contract, "runtime": claim["contract_code"],
    })
    amount = Amount.decode(claim["amount"].encode("ascii"))
    if (amount.asset_id, amount.decimals) != (asset_id, claim["decimals"]) or not amount.atoms:
        raise ValueError("The amount uses a different token or denomination")
    with closing(NativeHistory(wallet.read_json(source / "genesis.json"), claim["chain_id"],
                               seal_reader(source / "seals"), retain_blocks=False)) as history:
        prior = advance(history, claim["before"])
        actor = prior._state["accounts"].get(claim["actor"])
        if not actor or evm.native_address(actor["compute_id"]).rjust(64, "0") != sender:
            raise ValueError("The enrolled native actor differs from the token payer")
        opening = summary(prior, claim)
        current = advance(history, claim["after"])
        block = history.blocks[claim["after"]["height"] - 1]["body"]
        operations = block["transactions"]
        if len(operations) != 1 or submission.transaction_id(operations[0]) != claim["transaction"]:
            raise ValueError("The certified block must isolate the selected signed transfer")
        record = current._state["compute"]["receipts"].get(claim["transaction"], {})
        move = record.get("evm", {})
        if move.get("outcome") != "success" or move.get("logs") != [
            {"address": contract, "data": f"{amount.atoms:064x}", "topics": [TRANSFER, sender, recipient]}
        ]:
            raise ValueError("The certified token receipt differs from the exact transfer")
        body = operations[0]["body"]
        payload = body["payload"]
        call = payload.get("input", {})
        if (body["kind"] != "compute" or body["actor"] != claim["actor"] or payload.get("action") != "evm_call"
                or call.get("to") != contract or call.get("code") != claim["contract_code"]
                or call.get("value") != 0 or call.get("data") != TRANSFER_CALL + recipient + f"{amount.atoms:064x}"):
            raise ValueError("The signed transaction differs from the exact ERC-20 transfer")
        terminal = summary(current, claim)
    if (opening["decimals"] != claim["decimals"] or terminal["decimals"] != claim["decimals"]
            or opening["supply"] != terminal["supply"]
            or opening["sender"] - terminal["sender"] != amount.atoms
            or terminal["recipient"] - opening["recipient"] != amount.atoms):
        raise ValueError("The token supply, payer debit or recipient credit differs")
    return {
        "schema": "sovereign.erc20.typed-certified-transfer.v1",
        "chain_id": claim["chain_id"], "height": claim["after"]["height"], "transaction": claim["transaction"],
        "contract": contract, "contract_code": claim["contract_code"], "amount": json.loads(amount.encode()),
        "payer_before": str(opening["sender"]), "payer_after": str(terminal["sender"]),
        "recipient_before": str(opening["recipient"]), "recipient_after": str(terminal["recipient"]),
        "contract_supply": str(terminal["supply"]),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--claim", type=Path, required=True)
    parser.add_argument("--claim-sha256", required=True)
    args = parser.parse_args()
    raw = args.claim.read_bytes()
    if sha256(raw).hexdigest() != args.claim_sha256:
        parser.error("the selected claim does not match its independently retained digest")
    print(json.dumps(verify(args.archive, json.loads(raw)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
