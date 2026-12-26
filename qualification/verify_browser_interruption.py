"""Independently replay one isolated TEST browser journey from public evidence."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time

from cryptogenesis import history, ledger, submission, wallet_network
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.wallet_storage import regular_fd
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger


def require(ok, message):
    if not ok:
        raise ValueError(message)


def snapshot(path, limit=MAX_BYTES):
    with os.fdopen(regular_fd(path), "rb") as stream:
        data = stream.read(limit+1)
    require(len(data) <= limit, "oversized public fixture file")
    return data


def included(record, body, height):
    # Admission is an observation of this fixture, not a signed consensus fact.
    # Its gateway admitted each transaction at the preceding height.
    require(type(record) is dict and set(record) == {
        "id", "state", "admitted_height", "included_height", "included_block"
    }, "unexpected receipt fields")
    require(type(record["admitted_height"]) is int and record["admitted_height"] == height-1,
            "unexpected fixture admission height")
    require(record["state"] == "certified" and type(record["included_height"]) is int
            and record["included_height"] == height and record["included_block"] == ledger.block_id(body),
            "uncertified receipt")
    entries = [tx for tx in body["transactions"] if submission.transaction_id(tx) == record["id"]]
    require(len(entries) == 1, "receipt has no unique native transaction")
    return entries[0]["body"]


def verify_late(directory, profile, anchor, at_unix, digest, recent_lines, transaction_id, payer, supply):
    """Require every round seal and a matching externally pinned 15-block archive."""
    late = directory / "blocks-15.jsonl"
    checkpoint = loads(snapshot(directory / "checkpoint-15.json"))
    backend = StandardCrypto()
    final, keys = history.authenticate(profile["witness_policy"], profile["witness_pin"], checkpoint,
                                      at_unix=at_unix, previous=anchor, backend=backend)
    require(final["height"] == 15 and anchor["height"] == 4, "wrong witness height")
    history.require_dual_family_witnesses(profile["witness_policy"])
    observe = history._observes_history(keys, anchor, final)
    chain = StandardNativeLedger(profile["genesis"], backend)
    observe(chain, None)
    rounds = directory / "rounds"
    require(not rounds.is_symlink() and rounds.is_dir(), "wrong native round directory")
    # The loop below requires each named round. Refuse an additional suffix too.
    with os.scandir(rounds) as records:
        for count, _ in enumerate(records, 1):
            require(count <= 15, "unexpected native round files")
    archive_hash = sha256()
    copies = 0
    with os.fdopen(regular_fd(late), "rb") as stream:
        def frame(value):
            expected = canonical(value) + b"\n"
            require(stream.readline(len(expected)+1) == expected, "archive differs from native rounds")
            archive_hash.update(expected)

        frame({"format": "cryptogenesis.archive.v1", "genesis": profile["genesis"]})
        for height in range(1, 16):
            seal = loads(snapshot(rounds / f"{height:08d}.json"))
            chain = verify_certified(chain, seal)
            block = seal["native_block"]
            observe(chain, block)
            require(chain.height == height, "unexpected certified height")
            frame(block)
            if height <= 4:
                require(canonical(block) == recent_lines[height], "earlier archive prefix changed")
            copies += sum(submission.transaction_id(tx) == transaction_id for tx in block["body"]["transactions"])
        frame({"format": "cryptogenesis.archive.end.v1", "height": chain.height,
               "chain_id": chain.chain_id, "tip": chain.tip})
        require(not stream.read(1), "trailing archive data")
    require(archive_hash.hexdigest() == digest, "archive digest mismatch")
    accounts = chain.state["accounts"]
    require(copies == 1 and accounts[payer]["balance"] == 60 and accounts[payer]["nonce"] == 1
            and sum(row["balance"] for row in accounts.values()) == supply, "late payment or supply differs")
    return {"through_height": chain.height, "native_rounds": 15, "native_copies_of_payment": copies,
            "archive_sha256": digest, "final_tip": chain.tip, "archive_evaluated_at": at_unix}


def verify(directory, commitment, transaction_id, at_unix, *, archive_sha256=None, archive_at=None):
    def read(name):
        return loads(snapshot(directory / name))

    require(archive_at is None or (archive_sha256 is not None and archive_at >= at_unix),
            "archive observation cannot precede the recent proof")
    profile = read("profile.json")
    require(wallet_network.inspect_profile(profile, commitment) == "research", "expected a research profile")
    proof = read("settlement.json")
    receipt = read("receipt.json")
    registration = read("registration.json")
    data = snapshot(directory / "blocks.jsonl", 8*1024*1024)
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
    grant = included(registration, bodies[1], 2)
    paid = included(receipt, bodies[2], 3)
    require(receipt["id"] == transaction_id and grant["kind"] == "sponsor_account"
            and grant["payload"]["account"] == paid["actor"] and grant["payload"]["amount"] == 100
            and paid["kind"] == "transfer" and paid["nonce"] == 0
            and paid["payload"] == {"to": "recipient", "amount": 31, "fee": 9}, "payment or grant mismatch")
    accounts = chain.state["accounts"]
    payer = accounts[paid["actor"]]
    before = sum(row["balance"] for row in profile["genesis"]["accounts"].values())
    after = sum(row["balance"] for row in accounts.values())
    require(before == after and payer["balance"] == 60 and payer["nonce"] == 1, "balance or supply mismatch")
    result = {"scope": "isolated TEST, witnessed native replay", "evaluated_at": at_unix,
              "height": chain.height, "tip": anchor["block_id"], "transaction_id": transaction_id,
              "paid": 31, "fee": 9, "payer_remaining": 60, "nonce": 1,
              "supply_before": before, "supply_after": after}
    if archive_sha256 is not None:
        result.update(verify_late(directory, profile, anchor, archive_at if archive_at is not None else at_unix,
                                  archive_sha256, lines, transaction_id, paid["actor"], after))
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pin", required=True, help="previously recorded TEST profile commitment")
    parser.add_argument("--id", required=True, help="previously recorded TEST payment ID")
    parser.add_argument("--archive-sha256", help="require full 15-round replay with an independent archive digest")
    parser.add_argument("--historical-at", type=int,
                        help="evaluate archival validity at a recorded observation time, without claiming freshness")
    parser.add_argument("--archive-at", type=int, help="later historical observation time for the 15-round archive")
    args = parser.parse_args()
    if args.archive_at is not None and (args.historical_at is None or args.archive_sha256 is None):
        parser.error("--archive-at requires --historical-at and --archive-sha256")
    observed = int(time()) if args.historical_at is None else args.historical_at
    result = verify(args.directory, args.pin, args.id, observed,
                    archive_sha256=args.archive_sha256, archive_at=args.archive_at)
    result["historical"] = args.historical_at is not None
    print(json.dumps(result, indent=2, sort_keys=True))
