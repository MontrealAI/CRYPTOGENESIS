"""Inspect both historical sponsor-bound Jobs from an independently selected native snapshot and final quorum."""

import argparse
from gzip import GzipFile
from hashlib import file_digest, sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

from cryptogenesis import evolution_transitions, ledger, sdk, state_pages, wallet
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.wallet_app import WalletApplication
from cryptogenesis.wallet_sdk import Vault
from qualification import direct_round
from qualification.checkpoint_sync import page_name, state_head
from qualification.native_account_expansion import RECORDS_PER_SHARD
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import frontier_capture, native_sdk


def require(condition, message):
    if not condition:
        raise ValueError(message)


def readback(archive, expected, head, crypto_path):
    with archive.open("rb") as stream:
        require(file_digest(stream, "sha256").hexdigest() == expected, "archive differs from the trusted SHA-256")
    backend = StandardCrypto(memory_library=str(crypto_path))
    with ZipFile(archive) as history:
        genesis = loads(history.read("genesis.json"))
        chain = StandardNativeLedger(genesis, backend)
        header = loads(history.read("snapshot/manifest.json"))
        require(
            chain.chain_id == head["chain_id"] and header["head"] == head
            and state_pages.root(header["index"]) == head["state_root"],
            "snapshot differs from the selected head",
        )
        pages = set()

        def fetch(commitment):
            pages.add(commitment)
            return loads(history.read("snapshot/pages/" + page_name(commitment)))

        state = state_pages.restore(header["index"], fetch)
        require(chain.state_commitment(state) == head["state_root"], "restored state differs from the selected root")
        shard, offset = divmod(head["height"] - 1, RECORDS_PER_SHARD)
        with history.open(f"seals/{shard:05d}.jsonl.gz") as compressed, GzipFile(fileobj=compressed) as framed:
            for _ in range(offset + 1):
                line = framed.readline(MAX_BYTES + 2)
                require(line.endswith(b"\n") and len(line) <= MAX_BYTES + 1, "invalid final certificate framing")
            require(framed.read(1) == b"", "selected certificate is not terminal")
        seal = loads(line[:-1])
        block = seal["native_block"]
        body, votes = block["body"], block["certificate"]
        roster = state["validators"]
        require(
            seal["format"] == direct_round.FORMAT and ledger.block_id(body) == head["block_id"]
            and all(body[key] == head[key] for key in ("height", "chain_id", "state_root"))
            and evolution_transitions.uses(state, "consensus", evolution_transitions.CONSENSUS_V2)
            and set(votes).issubset(roster) and len(votes) >= chain.quorum
            and evolution_transitions.proposer(state, head["height"]) in votes,
            "terminal native quorum differs",
        )
        statement = evolution_transitions.direct_message(state, body)
        for voter, signatures in votes.items():
            policy = roster[voter]
            require(
                policy["threshold"] == 2 and set(signatures) == set(policy["keys"]) == set(ledger.PQ_ONLY_ALGORITHMS)
                and all(backend.verify(family, policy["keys"][family], value, statement)
                        for family, value in signatures.items()),
                "invalid native terminal vote",
            )
        agreements = loads(history.read("prospective-frontier.json"))["charter"]["agreements"]
    chain._state, chain._height, chain._tip = state, head["height"], head["block_id"]
    require(state_head(chain) == head, "wallet view differs from the trusted head")
    records = {}
    with TemporaryDirectory() as temporary:
        application = WalletApplication(SimpleNamespace(ledger=lambda: chain), Vault(Path(temporary) / "wallet"))
        for label, amount, status in (("single-unit", 17, "settled"), ("two-units", 5, "refunded")):
            terms = agreements[label]
            require(terms["chain_id"] == head["chain_id"] and terms["amount"] == amount, "funded terms differ")
            key = frontier_capture.job_id(terms)
            proof = native_sdk.record_proof(chain, "jobs", key)
            row = native_sdk.verify_record_proof(proof, head["state_root"], "jobs", key)
            inspected = native_sdk.inspect_application(chain, "jobs", key)
            document = loads(application.inspect_compute({"section": "jobs", "key": key})["document"])
            require(
                document == inspected and inspected["record"] == row
                and row["sponsor"] == terms["sponsor"] and row["status"] == status
                and row["amount"] == amount and row["escrow"] == 0,
                "wallet Job record differs",
            )
            refusals = {}
            for section, rejected in (("jobs", key[:-1]), ("contracts", key)):
                try:
                    application.inspect_compute({"section": section, "key": rejected})
                except ledger.LedgerError as error:
                    refusals[section] = str(error)
                else:
                    raise ValueError("invalid wallet inspection unexpectedly succeeded")
            records[label] = {
                "job_id": key, "sponsor": row["sponsor"], "status": status,
                "amount": amount, "escrow": row["escrow"], "proof_bytes": len(canonical(proof)),
                "proof_sha256": sha256(canonical(proof)).hexdigest(),
                "wallet_document_sha256": sha256(canonical(document)).hexdigest(), "refusals": refusals,
            }
    return {
        "schema": "stellar.recovered-wallet-jobs.v1", "archive_sha256": expected, "head": head,
        "asset_scope": "Local valueless RC.7 qualification history", "accounts": len(state["accounts"]),
        "snapshot_objects": len(pages), "native_voters": sorted(votes), "supply": sdk.native_supply(chain),
        "jobs": records,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--head", type=Path, required=True)
    parser.add_argument("--libcrypto", type=Path, required=True)
    args = parser.parse_args()
    print(canonical(readback(args.archive, args.sha256, wallet.read_json(args.head), args.libcrypto)).decode())
