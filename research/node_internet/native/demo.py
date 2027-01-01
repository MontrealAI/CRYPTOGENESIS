"""A disposable, single-host test of installed observer and relay processes. Only loopback."""
import asyncio
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import shutil
import socket
import ssl
import sys
from tempfile import TemporaryDirectory
import time

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat

from cryptogenesis import history, history_renewal, ledger, wallet, wallet_sdk
from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_network import profile_pin
from qualification.internet.routebook import SCHEMA, message, policy_id
from qualification.internet.routes import Transport, announce, require
from qualification.internet.stream_trial import issue
from qualification.internet.trial import Mirror
from qualification.wallet_journey import JourneyNetwork


class EndpointFixture(Mirror):
    """Ephemeral route identity, TLS key and signed loopback contact. No external listener."""

    def __init__(self, root, name, pin, address, role):
        self.files = {}
        self.server = None
        self.address = address
        self.lease = socket.socket(socket.AF_INET6 if address == "::1" else socket.AF_INET)
        self.lease.bind((address, 0))
        self.port = self.lease.getsockname()[1]
        now = datetime.now(timezone.utc)
        key = Ed25519PrivateKey.generate()
        label = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "disposable TEST")])
        cert = (x509.CertificateBuilder().issuer_name(label).subject_name(label).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=1))
                .not_valid_after(now + timedelta(hours=1)).sign(key, None))
        self.cert, self.keyfile = root / (name + ".crt"), root / (name + ".key")
        self.cert.write_bytes(cert.public_bytes(Encoding.PEM))
        self.keyfile.write_bytes(key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
        self.contact = announce(Ed25519PrivateKey.generate(), pin, address, self.port,
                                cert.public_bytes(Encoding.DER), role, int(time.time()))
        self.index()

    async def serve(self):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.load_cert_chain(self.cert, self.keyfile)
        self.server = await asyncio.start_server(self.handle, sock=self.lease, ssl=context)

    def stop(self):
        if self.server:
            self.server.close()
        else:
            self.lease.close()


async def process(*args):
    return await asyncio.create_subprocess_exec(sys.executable, "-IB", str(Path(sys.argv[0]).resolve()),
                                                *map(str, args), stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.PIPE)


async def once(*args, expected=0):
    worker = await process(*args)
    try:
        async with asyncio.timeout(180):
            data, errors = await worker.communicate()
        require(worker.returncode == expected and not errors, "unexpected observer result")
        return loads(data)
    finally:
        if worker.returncode is None:
            worker.kill()
            await worker.wait()


async def wait_for(worker, match):
    async with asyncio.timeout(180):
        while True:
            raw = await worker.stdout.readline()
            require(raw, "relay stopped")
            item = loads(raw)
            if match(item):
                return item


async def stop(worker):
    if worker.returncode is None:
        worker.terminate()
    await worker.wait()
    require(not await worker.stderr.read(), "unexpected relay diagnostic")


async def refused(io, contact, name):
    try:
        await io.get(contact, name)
    except ValueError:
        return
    raise ValueError("unexpected public object")


async def demo(*, fixture=False, processes=False):
    begin = time.monotonic()
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        root = Path(tmp)
        network = JourneyNetwork(root, stack, in_process=not processes)
        network.deliver.clear()
        witnesses, keys = history_renewal._fixture_policy(network.ledger.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS,
                                                         network.crypto)
        profile = dict(network.profile, witness_policy=witnesses, witness_pin=history.policy_digest(witnesses))
        pin = profile_pin(profile)
        publishers, signing = history_renewal._fixture_policy(network.ledger.chain_id, 1,
                                                              ledger.PQ_ONLY_ALGORITHMS, network.crypto)
        policy = dict(threshold=2, publishers=publishers["witnesses"], minimum_generation=1)

        def source(name, role, address="127.0.0.1"):
            m = EndpointFixture(root, name, pin, address, role)
            stack.callback(m.stop)
            return m

        directory, origin = source("directory", "directory"), source("origin", "archive")
        replacement, relay = source("next", "archive"), source("relay", "relay", "::1")
        await directory.serve()
        await origin.serve()

        def catalog(generation, *members):
            now = int(time.time())
            body = dict(schema=SCHEMA, profile=pin, policy=policy_id(policy), generation=generation,
                        issued=now, expires=now + 1200, contacts=[m.contact for m in members])
            return dict(body=body, approvals={name: wallet.sign_message(network.crypto, pair, message(body))
                                              for name, pair in list(signing.items())[:2]})

        def add():
            payment = network.payment("sponsor", "recipient", 1)
            if processes:
                from qualification.live_admission import submit
                require(submit(network.ingress, payment, standard=True)["accepted"], "native TEST admission")
                network.peers.collect(network.ledger.height + 1, network.roles)
            else:
                network.peers.include(payment)
            network.ledger = network.peers.ledger

        def configure(path, seeds):
            settings = dict(profile=profile, pin=pin, seeds=[s.contact for s in seeds], route_policy=policy)
            wallet.write_json(path, settings)
            return path, sha256(canonical(settings)).hexdigest()

        add()
        initial = catalog(1, origin, directory) if fixture else catalog(1, origin, relay, replacement)
        origin.offer(network)
        origin.files["head"]["checkpoint"] = issue(network, profile, keys)
        origin.files["routes"] = directory.files["routes"] = initial
        if fixture:
            path, digest = configure(root / "settings.json", [directory, origin])
            import json
            print(json.dumps(dict(settings=str(path), pin=digest, receipt=network.first_transaction, height=2)),
                  flush=True)
            await asyncio.to_thread(sys.stdin.buffer.read, 1)
            return
        second = origin.files.pop("seals/00000002")
        receipt = wallet_sdk.certify([network.peers.seals[0]["native_block"]], network.first_transaction)
        config = configure(root / "settings.json", [directory, origin, relay])
        lost = configure(root / "original.json", [directory, origin])
        state = root / "relay"
        flags = ["--loopback", "--receipt", network.first_transaction]
        launch = ["watch", *config, state, *flags, "--page", "1", "--interval", "1", "--max-backoff", "2",
                  "--mirror", relay.address, relay.port, relay.cert, relay.keyfile]
        relay.lease.close()
        worker = await process(*launch)
        io = Transport(pin, lab=True)
        try:
            first = await wait_for(worker, lambda r: r.get("staged") == 1)
            require(first["status"] == "hold" and not first["mirror_ready"], "staged exposure")
            await refused(io, relay.contact, "seals/00000001")
            broken = loads(canonical(second))
            broken["native_block"]["certificate"] = {}
            origin.files["seals/00000002"] = broken
            bad = await wait_for(worker, lambda r: "LedgerError" in r.get("failures", []))
            require(bad["staged"] == 1 and bad["status"] == "hold", "invalid successor")
            origin.files["seals/00000002"] = second
            steady = await wait_for(worker, lambda r: r.get("mirror_ready") and r["published"] == 2)
            require(steady["verified"]["receipt"] == receipt, "wrong H1 receipt")
            require(await io.get(relay.contact, "seals/00000002") == second, "exact H2 seal")
            for forbidden in ("health", "settings", "seals/00000003"):
                await refused(io, relay.contact, forbidden)
            occupied = await once("audit", *config, state, *flags, expected=2)
            require("AlreadyLocked" in occupied["failures"], "two local writers")
            origin.stop()
            directory.stop()
            stranded = await wait_for(worker, lambda r: r.get("status") == "hold" and r.get("mirror_ready"))
            require(stranded["verified"] is None, "self-mirroring is not upstream service")
            fresh = await once("watch", *config, root / "blank", *flags, "--once")
            require(fresh["verified"] == steady["verified"] and fresh["advanced"] == 2, "surviving IPv6 route")
            unreachable = await once("watch", *lost, root / "late", *flags, "--once", expected=1)
            require(unreachable["published"] == 0, "no hidden bootstrap")
            path = root / "contacts.json"
            wallet.write_json(path, initial)
            late = await once("watch", *lost, root / "late", *flags, "--once", "--catalog", path)
            require(late["verified"] == fresh["verified"], "external signed contact recovery")
            # A newly reachable replacement publishes a higher signed catalog under the original policy.
            add()
            add()
            newer = catalog(2, replacement, relay)
            replacement.offer(network)
            replacement.files["head"]["checkpoint"] = issue(network, profile, keys)
            replacement.files["routes"] = newer
            await replacement.serve()
            advanced = await wait_for(worker, lambda r: r.get("published") == 4 and r["mirror_ready"])
            require(advanced["catalog_generation"] == 2 and advanced["verified"]["receipt"] == receipt and
                    advanced["verified"]["state"] == network.ledger.state_commitment(), "replacement")
            replacement.stop()
            await wait_for(worker, lambda r: r.get("status") == "hold" and r.get("mirror_ready"))
        finally:
            await stop(worker)
        audit = await once("audit", *config, state, *flags)
        require(audit["requests"] == 0 and audit["historical"]["receipt"] == receipt, "cold audit")
        restarted = await process(*launch)
        try:
            restarted_status = await wait_for(restarted, lambda r: r.get("mirror_ready"))
            require(restarted_status["status"] == "hold", "no upstream after restart")
            original = await once("watch", *config, root / "blank", *flags, "--once")
            require(original["advanced"] == 2 and original["verified"] == advanced["verified"], "exact suffix")
            low = int(shutil.disk_usage(root).free // (1 << 20)) + 128
            held = await once("watch", *config, root / "disk", *flags, "--once", "--min-free-mib", low, expected=1)
            require("CapacityHold" in held["failures"] and not held["requests"], "free space reserve")
            cap = await once("watch", *config, root / "blank", *flags, "--once", "--max-db-mib", 1, expected=1)
            require("CapacityHold" in cap["failures"], "database volume")
            limited = await once("watch", *config, root / "small", *flags, "--once", "--in-mib-hour", 1, expected=1)
            require(0 < limited["staged"] < 4 and limited["verified"] is None, "bounded partial progress")
            resumed = await once("watch", *config, root / "small", *flags, "--once")
            require(resumed["verified"] == advanced["verified"] and resumed["advanced"] + limited["staged"] == 4,
                    "resume a capacity-limited transfer")
            result = await wait_for(restarted, lambda r: r.get("served_objects", 0) >= 8)
            require(result["status"] == "hold", "observing local service is not external confirmation")
        finally:
            await stop(restarted)
        return dict(schema="omega.native.follower.exercise.v1", status="verified", scope="isolated-test",
                    hosts=1, administrators=1, validator_processes=4 if processes else 0,
                    native_fixture="multi-process-mTLS" if processes else "in-process",
                    relay_process_starts=2, tls="1.3", upstream="IPv4", surviving_relay="IPv6",
                    dual_pq_publishers=2, dual_pq_witnesses=2, registered_per_group=3,
                    catalog_generations=[1, 2], initial_staged=first["staged"], fresh_client_advance=fresh["advanced"],
                    resumed_client_advance=original["advanced"], quota_staged=limited["staged"],
                    quota_resumed=resumed["advanced"], out_of_band_catalog_rejoin=True, cold_audit_requests=0,
                    held_without_upstream=True, refused=["pending-seal", "invalid-certificate", "health", "settings",
                        "future-seal", "second-writer", "lost-bootstrap", "disk-reserve", "database-capacity"],
                    relay_restarted_objects=result["served_objects"], relay_restarted_body_bytes=result["served_bytes"],
                    elapsed_ms=round((time.monotonic()-begin)*1000), original_receipt=receipt,
                    final_height=4, chain=profile["chain_id"], tip=network.ledger.tip,
                    state=network.ledger.state_commitment(), financial_authority=False)
