"""Read-only TEST discovery. Transport identities have no ledger authority."""
import asyncio
from dataclasses import dataclass
from hashlib import sha256
from ipaddress import ip_address, ip_network
import re
import secrets
import ssl
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from cryptogenesis.codec import canonical, loads, MAX_BYTES

DOMAIN = b"sovereign.test.routes.v1\0"


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class Budget:
    # Local work per poll, not a population or consensus constraint.
    probes: int = 24
    fanout: int = 4
    referrals: int = 16
    timeout: int = 5
    payload: int = 32 << 20
    page: int = 64


def announce(key, profile, address, port, certificate, role, issued, lifetime=3600):
    body = dict(version=1, profile=profile, address=address, port=port, role=role,
                tls=sha256(certificate).hexdigest(), identity=key.public_key().public_bytes_raw().hex(),
                issued=issued, expires=issued + lifetime)
    return dict(body=body, signature=key.sign(DOMAIN + canonical(body)).hex())


def check(record, profile, lab=False):
    require(set(record) == {"body", "signature"}, "envelope")
    b = record["body"]
    require(set(b) == {"version", "profile", "address", "port", "role", "tls",
                       "identity", "issued", "expires"}, "fields")
    require(type(b["version"]) is int and b["version"] == 1 and b["profile"] == profile
            and b["role"] in ("directory", "archive", "relay"), "network or role")
    require(type(b["issued"]) is type(b["expires"]) is int and
            b["issued"] <= int(time.time()) < b["expires"] <= b["issued"] + 86400, "time")
    ip = ip_address(b["address"])
    require(str(ip) == b["address"] and "%" not in str(ip) and type(b["port"]) is int, "literal")
    if lab:
        require(ip.is_loopback and 0 < b["port"] <= 65535, "loopback only")
    else:
        require(ip.is_global and not ip.is_multicast and not ip.is_reserved and b["port"] == 443
                and (ip.version == 4 or (ip in ip_network("2000::/3") and not ip.sixtofour
                                         and not ip.teredo)), "public HTTPS only")
    for value, length in ((b["tls"], 64), (b["identity"], 64), (record["signature"], 128)):
        require(re.fullmatch("[a-f0-9]{%d}" % length, value), "encoding")
    key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(b["identity"]))
    key.verify(bytes.fromhex(record["signature"]), DOMAIN + canonical(b))
    return b


class Transport:
    def __init__(self, profile, budget=Budget(), lab=False):
        self.profile, self.budget, self.lab = profile, budget, lab
        self.used = self.requests = 0

    async def get(self, record, name, limit=MAX_BYTES):
        b = check(record, self.profile, self.lab)
        host, port = b["address"], b["port"]
        # Exact DER fingerprint from the signed contact replaces DNS and Web PKI.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        self.requests += 1
        async with asyncio.timeout(self.budget.timeout):
            reader, writer = await asyncio.open_connection(host, port, ssl=context,
                                                           server_hostname="", limit=8192)
            try:
                cert = writer.get_extra_info("ssl_object").getpeercert(True)
                require(sha256(cert).hexdigest() == b["tls"], "TLS pin")
                authority = f"[{host}]" if ":" in host else host
                writer.write(f"GET /omega/{name}.json HTTP/1.1\r\nHost: {authority}:{port}\r\n"
                             "Connection: close\r\n\r\n".encode("ascii"))
                await writer.drain()
                header = await reader.readuntil(b"\r\n\r\n")
                status, *fields = header.lower().split(b"\r\n")
                require(re.fullmatch(rb"http/1\.[01] 200 [^\r\n]*", status), "HTTP status")
                lengths = [f.split(b":", 1)[1].strip() for f in fields if f.startswith(b"content-length:")]
                require(len(lengths) == 1 and lengths[0].isdigit() and
                        not any(f.startswith((b"transfer-encoding:", b"content-encoding:")) for f in fields),
                        "framing")
                size = int(lengths[0])
                require(0 < size <= min(limit, self.budget.payload - self.used), "payload limit")
                self.used += size
                return loads(await reader.readexactly(size))
            finally:
                writer.transport.abort()


def diverse(rows):
    """Round-robin by network prefix, random within each group."""
    groups = {}
    for row in rows:
        addr = ip_address(row["body"]["address"])
        network = ip_network((addr, 24 if addr.version == 4 else 48), strict=False)
        groups.setdefault(network, []).append(row)
    rng = secrets.SystemRandom()
    for group in groups.values():
        rng.shuffle(group)
    while groups:
        networks = list(groups)
        rng.shuffle(networks)
        for network in networks:
            yield groups[network].pop()
            if not groups[network]:
                del groups[network]


async def discover(io, seeds, cached):
    budget = io.budget
    seen, good, failures = set(), [], []

    def valid(rows):
        for row in rows:
            try:
                check(row, io.profile, io.lab)
            except (TypeError, ValueError, KeyError, InvalidSignature) as exc:
                failures.append(type(exc).__name__)
            else:
                yield row

    async def probe(row):
        try:
            page = await io.get(row, "index", 65536)
            require(set(page) == {"self", "peers"} and type(page["peers"]) is list
                    and len(page["peers"]) <= budget.referrals, "exchange")
            current = check(page["self"], io.profile, io.lab)
            require(all(current[k] == row["body"][k] for k in ("identity", "address", "port", "tls"))
                    and current["issued"] >= row["body"]["issued"], "different endpoint")
            good.append(page["self"])
            return list(valid(page["peers"]))
        except (TypeError, ValueError, KeyError, InvalidSignature, OSError,
                asyncio.IncompleteReadError, asyncio.LimitOverrunError) as exc:
            failures.append(type(exc).__name__)
            return []

    pending = list(diverse(valid(seeds))) + list(diverse(valid(cached)))
    while pending and len(seen) < budget.probes:
        batch = []
        while pending and len(batch) < min(budget.fanout, budget.probes - len(seen)):
            row = pending.pop(0)
            key = tuple(row["body"][k] for k in ("identity", "address", "port", "tls"))
            if key not in seen:
                seen.add(key)
                batch.append(row)
        replies = await asyncio.gather(*(probe(row) for row in batch))
        # Interleave referrals so a single directory cannot occupy the entire next wave.
        for i in range(budget.referrals):
            pending.extend(group[i] for group in replies if len(group) > i)
    return list(diverse(good)), failures
