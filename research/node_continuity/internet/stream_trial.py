"""Real native TEST, disposable loopback certificates. No production profile or authority."""
import asyncio
from contextlib import ExitStack, closing
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sqlite3
from tempfile import TemporaryDirectory
import time

from cryptogenesis import history, history_renewal, ledger, wallet_sdk
from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_network import profile_pin
from qualification.live_admission import submit
from qualification.wallet_journey import JourneyNetwork
from .export import snapshot
from .observer import install, poll, read
from .routes import Budget, require
from .stream import Stream
from .trial import Mirror


def issue(network, profile, keys):
    now = int(time.time())
    policy = profile["witness_policy"]
    statement = dict(schema=history.STATEMENT, chain_id=network.ledger.chain_id,
                     policy_digest=profile["witness_pin"], policy_version=policy["version"],
                     height=network.ledger.height, block_id=network.ledger.tip,
                     state_root=network.ledger.state_commitment(), issued_at=now,
                     valid_until=now + policy["maximum_age_seconds"])
    return history.assemble([history._sign(name, pair, statement, policy, network.crypto)
                             for name, pair in list(keys.items())[:policy["witness_threshold"]]])


async def campaign(root, stack, *, processes=True):
    network = JourneyNetwork(root, stack, in_process=not processes)
    network.deliver.clear()
    policy, keys = history_renewal._fixture_policy(network.ledger.chain_id, 1,
                                                   ledger.PQ_ONLY_ALGORITHMS, network.crypto)
    profile = dict(network.profile, witness_policy=policy, witness_pin=history.policy_digest(policy))
    pin = profile_pin(profile)

    async def start(addr, role):
        peer = await Mirror().start(root, pin, addr, role)
        stack.callback(peer.server.close)
        return peer

    def measure(label, result, start):
        record = {k: result[k] for k in ("status", "requests", "payload_reserved", "failures",
                                         "published", "staged", "advanced", "replayed_in_session") if k in result}
        print(json.dumps(dict(label=label, seconds=round(time.monotonic() - start, 4), **record)), flush=True)
        return result

    async def step(label, stream, **kwargs):
        begin = time.monotonic()
        result = await stream.poll(network.first_transaction, lab=True, **kwargs)
        return measure(label, result, begin)

    source = await start("127.0.0.1", "archive")
    seed = await start("::1", "directory")
    remote = await start("::1", "relay")
    config = dict(profile=profile, pin=pin, seeds=[seed.contact, source.contact])
    expected = sha256(canonical(config)).hexdigest()
    genesis_receipt = wallet_sdk.certify([network.peers.seals[0]["native_block"]], network.first_transaction)
    h1 = issue(network, profile, keys)
    payment = network.payment("sponsor", "recipient", 7)
    if processes:
        peers, seats = network.peers, network.roles
        peers.stop(seats[3])
        peers.stop(seats[2])
        require(submit(network.ingress, payment, standard=True)["accepted"], "intake")
        require(submit(network.ingress, payment, standard=True)["duplicate"], "duplicate")
        await asyncio.sleep(1)
        require(all(peers.status(name, 1)["height"] == 1 for name in seats[:2]), "partition")
        peers.start([seats[2]])
        peers.collect(2, seats[:3])
        peers.start([seats[3]])
        require(peers.status(seats[3], 2)["tip"] == peers.ledger.tip, "catch-up")
        require(not submit(network.ingress, payment, standard=True)["accepted"], "repeat settlement")
    else:
        network.peers.include(payment)
    network.ledger = network.peers.ledger
    require(network.ledger.height == 2, "quorum recovery")
    h2 = issue(network, profile, keys)
    source.offer(network)
    source.files["head"]["checkpoint"] = h2
    file = root / "observer.db"
    with closing(sqlite3.connect(file)) as db, closing(Stream(db, config, expected)) as stream:
        small = await step("payload exhausted", stream, budget=Budget(payload=8192))
        require(small["status"] == "hold" and small["advanced"] == 0, "payload refusal")
        prefix = await step("one seal below H2 witness", stream, budget=Budget(page=1))
        require(prefix["status"] == "hold" and prefix["staged"] == 1
                and read(db, "head") is None and prefix["verified"] is None, "premature publish")
        require(stream.audit(network.first_transaction)["historical"] is None, "early receipt")
        try:
            snapshot(db, root / "premature")
        except ValueError:
            pass
        else:
            raise ValueError("premature export")
    # Replace the only archive after the first durable page. The second has no H1 file.
    remote.offer(network)
    remote.files["head"]["checkpoint"] = h1
    first = remote.files.pop("seals/00000001")
    seed.index(remote.contact)
    source.server.close()
    victim = "seals/00000002"
    valid = remote.files[victim]
    with closing(sqlite3.connect(file)) as db, closing(Stream(db, config, expected)) as stream:
        stale = await step("witness rollback during catch-up", stream)
        require(stale["status"] == "hold" and stale["staged"] == 1, "lower witness accepted")
        seed.server.close()
        remote.files["head"]["checkpoint"] = h2
        remote.files[victim] = loads(canonical(valid))
        remote.files[victim]["native_block"]["certificate"] = {}
        bad = await step("invalid successor", stream)
        require(bad["status"] == "hold" and bad["staged"] == 1, "bad seal retained")
        remote.files[victim] = valid
        recovered = await step("cached IPv6 suffix after reopen", stream)
        require(recovered["verified"]["receipt"] == genesis_receipt and recovered["advanced"] == 1
                and recovered["verified"]["state"] == network.ledger.state_commitment(), "wrong receipt or root")
        again = await step("warm receipt", stream)
        require(again["verified"] == recovered["verified"] and again["replayed_in_session"] == 2,
                "replayed prefix")
        remote.files["head"]["height"] = 1
        require((await step("stale head", stream))["status"] == "hold", "stale height")
        remote.files["head"]["height"] = 2
        remote.files["head"]["tip"] = network.ledger.chain_id
        require((await step("different tip", stream))["status"] == "hold", "tip mismatch")
        remote.files["head"]["tip"] = network.ledger.tip
        snapshot(db, root / "export")
        require(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), "database check")
        with closing(sqlite3.connect(file)) as other:
            other.execute("INSERT INTO settings VALUES ('test',?)", (b'0',))
            other.commit()
        try:
            await stream.poll(lab=True)
        except sqlite3.DatabaseError:
            pass
        else:
            raise ValueError("unexpected writer accepted")
    # Same DB, same TLS source, same witness, same receipt. The original reader replays the whole prefix.
    with closing(sqlite3.connect(file)) as db:
        install(db, config, expected)
        begin = time.monotonic()
        baseline = measure("full replay comparator", await poll(db, config, network.first_transaction, lab=True), begin)
        require(baseline["verified"] == recovered["verified"], "reader disagreement")
    file.unlink()
    remote.files["seals/00000001"] = first
    replacement = dict(config, seeds=[seed.contact, remote.contact])
    with closing(sqlite3.connect(file)) as db, closing(Stream(db, replacement, sha256(canonical(replacement)).hexdigest())) as stream:
        restored = await step("erase DB, repin surviving route, replay", stream)
        require(restored["verified"] == recovered["verified"] and restored["advanced"] == 2, "recovery")
        size = file.stat().st_size
    print(json.dumps(dict(chain=network.ledger.chain_id, tip=network.ledger.tip,
                          receipt=genesis_receipt, distinct_hosts=1, validator_processes=4 if processes else 0,
                          administrative_domains=1, bytes_on_disk=size,
                          parent_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    with TemporaryDirectory() as directory, ExitStack() as resources:
        asyncio.run(campaign(Path(directory), resources))
