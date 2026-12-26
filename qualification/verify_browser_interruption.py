"""Independently replay one isolated TEST browser journey from public evidence."""
from argparse import ArgumentParser
import json
from pathlib import Path
from time import time
from tempfile import TemporaryDirectory
import os

from cryptogenesis.wallet_storage import regular_fd

from cryptogenesis import history, ledger, submission, wallet_network
from cryptogenesis.codec import canonical, loads
from qualification.unified_network import StandardCrypto


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(directory, commitment, transaction_id, at_unix):
    def snapshot(name, limit=2*1024*1024):
        with os.fdopen(regular_fd(directory / name), "rb") as stream:
            data = stream.read(limit+1)
        require(len(data) <= limit, "oversized public fixture file")
        return data

    def read(name):
        return loads(snapshot(name))

    profile = read("profile.json")
    require(wallet_network.inspect_profile(profile, commitment) == "research", "expected a research profile")
    proof = read("settlement.json")
    receipt = read("receipt.json")
    registration = read("registration.json")
    data = snapshot("blocks.jsonl", 8*1024*1024)
    checkpoint = proof["checkpoint"]
    # Use the exact same archive bytes for native validation and receipt reconstruction.
    with TemporaryDirectory() as temp:
        archive = Path(temp)/"history.jsonl"
        archive.write_bytes(data)
        chain, anchor = history.verify_history(
            archive, profile["witness_policy"], profile["witness_pin"], checkpoint, at_unix=at_unix,
            minimum_height=profile["minimum_height"], backend=StandardCrypto())
    require(chain.height == 4 and profile["chain_id"] == chain.chain_id, "wrong chain or fixture height")
    lines = data.splitlines()
    bodies = [loads(line)["body"] for line in lines[1:-1]]
    require(len(bodies) == 4, "wrong archive length")
    expected = submission.browser_settlement(
        chain, checkpoint, lambda height: bodies[height - 1], transaction_id, at_unix=at_unix)
    require(canonical(expected) == canonical(proof), "receipt proof differs from native history")

    def included(record, height):
        body = bodies[height - 1]
        require(record["state"] == "certified" and record["included_height"] == height
                and record["included_block"] == ledger.block_id(body), "uncertified receipt")
        entries = [tx for tx in body["transactions"] if submission.transaction_id(tx) == record["id"]]
        require(len(entries) == 1, "receipt has no unique native transaction")
        return entries[0]["body"]

    grant = included(registration, 2)
    paid = included(receipt, 3)
    require(receipt["id"] == transaction_id and grant["kind"] == "sponsor_account"
            and grant["payload"]["account"] == paid["actor"] and grant["payload"]["amount"] == 100
            and paid["kind"] == "transfer" and paid["nonce"] == 0
            and paid["payload"] == {"to": "recipient", "amount": 31, "fee": 9}, "payment or grant mismatch")
    accounts = chain.state["accounts"]
    payer = accounts[paid["actor"]]
    before = sum(row["balance"] for row in profile["genesis"]["accounts"].values())
    after = sum(row["balance"] for row in accounts.values())
    require(before == after and payer["balance"] == 60 and payer["nonce"] == 1, "balance or supply mismatch")
    return {"scope": "isolated TEST, witnessed native replay", "evaluated_at": at_unix,
            "height": chain.height, "tip": anchor["block_id"], "transaction_id": transaction_id,
            "paid": 31, "fee": 9, "payer_remaining": 60, "nonce": 1,
            "supply_before": before, "supply_after": after}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pin", required=True, help="previously recorded TEST profile commitment")
    parser.add_argument("--id", required=True, help="previously recorded TEST payment ID")
    parser.add_argument("--historical-at", type=int,
                        help="evaluate archival validity at a recorded observation time, without claiming freshness")
    args = parser.parse_args()
    observed = int(time()) if args.historical_at is None else args.historical_at
    result = verify(args.directory, args.pin, args.id, observed)
    result["historical"] = args.historical_at is not None
    print(json.dumps(result, indent=2, sort_keys=True))
