"""Disposable one-host TEST only. Use real TLS sockets, never retained profiles."""
import asyncio
import os
from contextlib import ExitStack, closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import resource
import sqlite3
import ssl
from tempfile import TemporaryDirectory
import time

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption

from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_network import profile_pin
from cryptogenesis.submission import transaction_id
from qualification.live_admission import submit
from qualification.wallet_journey import JourneyNetwork
from .observer import install, poll, read
from .routes import announce, require


class Mirror:
    async def start(self, home, profile, address, role, key=None):
        self.files = {}
        now = datetime.now(timezone.utc)
        tls = Ed25519PrivateKey.generate()
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "temporary TEST")])
        cert = (x509.CertificateBuilder().issuer_name(name).subject_name(name)
                .public_key(tls.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(hours=1))
                .sign(tls, None))
        path = home / "temporary.pem"
        path.write_bytes(tls.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
                         + cert.public_bytes(Encoding.PEM))
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(path)
        path.unlink()
        self.server = await asyncio.start_server(self.handle, address, 0, ssl=context)
        self.key = key or Ed25519PrivateKey.generate()
        self.contact = announce(self.key, profile, address, self.server.sockets[0].getsockname()[1],
                                cert.public_bytes(Encoding.DER), role, int(time.time()))
        self.index()
        return self

    def index(self, *peers):
        self.files["index"] = dict(self=self.contact, peers=list(peers))

    def offer(self, network):
        self.files["head"] = dict(checkpoint=loads(network.bundle_path.read_bytes()),
                                  height=network.ledger.height, tip=network.ledger.tip)
        for i, seal in enumerate(network.peers.seals, 1):
            self.files[f"seals/{i:08d}"] = seal

    async def handle(self, reader, writer):
        try:
            request = await reader.readuntil(b"\r\n\r\n")
            name = request.split(b" ")[1].decode().removeprefix("/omega/").removesuffix(".json")
            if name in self.files:
                body = canonical(self.files[name])
                writer.write(f"HTTP/1.1 200 OK\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body)
            else:
                writer.write(b"HTTP/1.1 404 Missing\r\n\r\n")
            await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            # Refusal of an unpinned certificate closes before the HTTP request.
            pass
        finally:
            writer.close()


async def campaign(root, stack):
    network = JourneyNetwork(root, stack, in_process=False)
    network.deliver.clear()
    profile = profile_pin(network.profile)

    async def mirror(address, role, key=None):
        m = await Mirror().start(root, profile, address, role, key)
        stack.callback(m.server.close)
        return m

    one = await mirror("127.0.0.1", "directory")
    two = await mirror("::1", "directory")
    provider = await mirror("127.0.0.1", "archive")
    provider.offer(network)
    forged = dict(provider.contact, signature="00"*64)
    one.index(forged)
    two.index(provider.contact)
    config = dict(profile=network.profile, pin=profile, seeds=[one.contact, two.contact])
    pin = sha256(canonical(config)).hexdigest()
    records = []

    async def run(label, identity, expected):
        start = time.monotonic()
        with closing(sqlite3.connect(root / "observer.db")) as db:
            install(db, config, pin)
            result = await poll(db, config, identity, lab=True)
            saved = read(db, "head")
            records.append(dict(label=label, seconds=round(time.monotonic()-start, 3),
                                height=saved["height"], routes=len(result["routes"]),
                                **{k: result[k] for k in ("requests", "failures", "payload_reserved", "status")}))
            print(json.dumps(records[-1]), flush=True)
            require(saved["height"] == expected, "wrong height")
            if result["status"] == "verified":
                require(result["verified"]["receipt"]["id"] == identity, "receipt mismatch")
            return result

    first = await run("fresh", network.first_transaction, 1)
    require(first["status"] == "verified" and "InvalidSignature" in first["failures"], "discovery")
    require(first["verified"]["receipt"]["height"] == 1, "first receipt")
    peers, seats = network.peers, network.roles
    peers.stop(seats[3])
    peers.stop(seats[2])
    payment = network.payment("sponsor", "recipient", 7)
    require(submit(network.ingress, payment, standard=True)["accepted"], "intake")
    require(submit(network.ingress, payment, standard=True)["duplicate"], "duplicate")
    await asyncio.sleep(1)
    require(all(peers.status(name, 1)["height"] == 1 for name in seats[:2]), "partition")
    print(json.dumps(dict(available=2, required=3, observed_height=1, duplicate_intake=True)), flush=True)
    recovery = time.monotonic()
    peers.start([seats[2]])
    peers.collect(2, seats[:3])
    network.ledger = peers.ledger
    peers.start([seats[3]])
    require(peers.status(seats[3], 2)["tip"] == network.ledger.tip, "missed block")
    require(not submit(network.ingress, payment, standard=True)["accepted"], "repeat settlement")
    print(json.dumps(dict(recovery_seconds=round(time.monotonic()-recovery, 3), height=2)), flush=True)
    require(peers.seals[1]["native_block"]["body"]["transactions"] == [payment], "settlement count")
    replacement = await mirror("::1", "relay", provider.key)
    replacement.offer(network)
    provider.index(replacement.contact)
    one.server.close()
    two.server.close()
    victim = "seals/00000002"
    valid = replacement.files[victim]
    replacement.files[victim] = loads(canonical(valid))
    replacement.files[victim]["native_block"]["certificate"] = {}
    await run("corrupt successor", network.first_transaction, 1)
    provider.server.close()
    refused = await run("no valid provider", network.first_transaction, 1)
    require(refused["status"] == "hold", "accepted invalid certificate")
    replacement.files[victim] = valid
    final = await run("cached IPv6 replacement", transaction_id(payment), 2)
    require(final["verified"]["tip"] == network.ledger.tip, "tip")
    again = await run("old receipt", network.first_transaction, 2)
    require(again["verified"]["receipt"] == first["verified"]["receipt"], "history")
    replacement.files["head"]["height"] = 1
    rollback = await run("stale head", network.first_transaction, 2)
    require(rollback["status"] == "hold", "accepted rollback")
    replacement.offer(network)
    if binary := os.getenv("OMEGA_TEST_KUBO"):
        from .replica import replicate
        with closing(sqlite3.connect(root / "observer.db")) as db:
            print(json.dumps(replicate(db, network.profile, Path(binary), network.first_transaction)), flush=True)
    print(json.dumps(dict(chain=network.profile["chain_id"], tip=network.ledger.tip, receipt=final["verified"]["receipt"],
                          maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)), flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as directory, ExitStack() as resources:
        asyncio.run(campaign(Path(directory), resources))
