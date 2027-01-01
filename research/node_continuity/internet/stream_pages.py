"""Cross the wire-object boundary without changing the native certificate encoding."""
import argparse
import asyncio
from contextlib import ExitStack, closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import time

from cryptogenesis import history_renewal, history, ledger, wallet, wallet_sdk
from cryptogenesis.codec import canonical, loads, MAX_BYTES
from cryptogenesis.wallet_network import profile_pin
from qualification.wallet_journey import JourneyNetwork
from .export import snapshot
from .observer import read
from .routes import Budget, require
from .stream import Stream
from .stream_trial import issue
from .trial import Mirror


def python():
    return [sys.executable, *(["-I"] if sys.flags.isolated else []), "-m"]


async def child(root, pin):
    config = wallet.read_json(root / "settings.json")
    db = sqlite3.connect(root / "observer.db")
    stream = Stream(db, config, pin)
    report = await stream.poll(lab=True, budget=Budget(page=3))
    require(report["status"] == "hold" and report["staged"] == 3 and read(db, "head") is None,
            "pending page is not an export")
    print(json.dumps({"first_page": report["staged"], "reserved": report["payload_reserved"]}), flush=True)
    os._exit(31)  # Disposable worker only. Leave no chance for cleanup or a graceful SQLite close.


async def campaign(root, stack, blocks):
    start = time.monotonic()
    network = JourneyNetwork(root, stack, in_process=True)
    network.deliver.clear()
    for _ in range(1, blocks):
        network.peers.include(network.payment("sponsor", "recipient", 1))
        network.ledger = network.peers.ledger
    policy, keys = history_renewal._fixture_policy(network.ledger.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, network.crypto)
    profile = dict(network.profile, witness_policy=policy, witness_pin=history.policy_digest(policy))
    pin = profile_pin(profile)
    bundle = issue(network, profile, keys)
    archive = await Mirror().start(root, pin, "::1", "archive")
    stack.callback(archive.server.close)
    directory = await Mirror().start(root, pin, "127.0.0.1", "directory")
    stack.callback(directory.server.close)
    archive.offer(network)
    archive.files["head"]["checkpoint"] = bundle
    settings = dict(profile=profile, pin=pin, seeds=[directory.contact, archive.contact])
    expected = sha256(canonical(settings)).hexdigest()
    wallet.write_json(root / "settings.json", settings)
    wallet.write_json(root / "genesis.json", profile["genesis"])
    process = await asyncio.create_subprocess_exec(*python(), "qualification.internet.stream_pages",
                                                   "--child", str(root), expected, stdout=asyncio.subprocess.PIPE)
    out, _ = await process.communicate()
    require(process.returncode == 31, "expected abrupt exit after first page")
    first = loads(out)
    for h in range(1, 4):
        del archive.files[f"seals/{h:08d}"]
    directory.server.close()
    pages = [first["first_page"]]
    reserved = first["reserved"]
    with closing(sqlite3.connect(root / "observer.db")) as db, closing(Stream(db, settings, expected)) as stream:
        require(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "integrity after hard exit")
        while stream.reader.ledger.height < blocks:
            result = await stream.poll(network.first_transaction, lab=True, budget=Budget(page=2))
            pages.append(result["advanced"])
            reserved += result["payload_reserved"]
            require(0 < result["advanced"] <= 2, "no progress")
            if stream.reader.ledger.height < blocks:
                require(result["status"] == "hold" and read(db, "head") is None, "early publication")
        require(result["status"] == "verified" and result["replayed_in_session"] == blocks, "replay count")
        receipt = wallet_sdk.certify([network.peers.seals[0]["native_block"]], network.first_transaction)
        require(result["verified"]["receipt"] == receipt and
                result["verified"]["state"] == network.ledger.state_commitment(), "receipt or root")
        snapshot(db, root / "stream-export")
    digest = sha256()
    total = 0
    directory = root / "stream-export" / "seals"
    for n, original in enumerate(network.peers.seals, 1):
        raw = (directory / f"{n:08d}.json").read_bytes()
        require(raw == canonical(original) and len(raw) <= MAX_BYTES, "exact seal bytes")
        total += len(raw)
        digest.update(len(raw).to_bytes(8, "big") + raw)
    require(total > MAX_BYTES, "need a history larger than a v1 wire object")
    reader = await asyncio.create_subprocess_exec(*python(), "qualification.native_history",
        "--genesis", str(root / "genesis.json"), "--seals", str(directory),
        "--expected-chain-id", profile["chain_id"], "--expected-height", str(blocks),
        "--expected-tip", network.ledger.tip, stdout=asyncio.subprocess.PIPE)
    output, _ = await reader.communicate()
    require(reader.returncode == 0 and loads(output)["tip"] == network.ledger.tip, "fresh process replay")
    print(json.dumps(dict(hosts=1, validator_processes=0, native_in_process=True,
                          blocks=blocks, pages=pages, abrupt_exit=process.returncode,
                          prefix_removed=3, canonical_seal_bytes=total, payload_reserved=reserved,
                          sha256_u64be_framed=digest.hexdigest(), state=network.ledger.state_commitment(),
                          separate_reader=loads(output), receipt=receipt,
                          seconds=round(time.monotonic()-start, 4))), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blocks", type=int, default=8)
    parser.add_argument("--child", nargs=2)
    args = parser.parse_args()
    if args.child:
        asyncio.run(child(Path(args.child[0]), args.child[1]))
    else:
        with TemporaryDirectory() as directory, ExitStack() as stack:
            asyncio.run(campaign(Path(directory), stack, args.blocks))
