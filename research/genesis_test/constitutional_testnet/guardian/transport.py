"""Disposable TEST transport. One bounded request per mutually authenticated loopback connection."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import re
import signal
import socket
import ssl
import stat
import time

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID as Usage, NameOID

HOST = "127.0.0.1"
LIMIT = 512 * 1024
TIMEOUT = 10
PEM = serialization.Encoding.PEM


def _require(ok):
    if not ok:
        raise ValueError("HOLD")


def _private(folder):
    info = folder.lstat()
    _require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
             and not info.st_mode & 0o077 and folder.resolve() == folder.absolute())


def _write(path, data):
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
        f.write(data)


def _name(label):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, label)])


def issue(directory: Path, servers: list[str], clients: list[str]) -> dict[str, str]:
    """Create one ephemeral authority and fresh, role-specific leaf credentials."""
    names = servers + clients
    _require(servers and clients and all(re.fullmatch("[a-zA-Z0-9_-]{1,64}", n) for n in names)
             and len(set(names)) == len(names))
    directory.mkdir(mode=0o700, exist_ok=True)
    _private(directory)
    for name in names:
        (directory / name).mkdir(mode=0o700)
    now = datetime.now(timezone.utc)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    issuer = _name("Ephemeral loopback TEST CA")
    authority = x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key())

    def certificate(subject, key, role=None):
        ca = role is None
        public = key.public_key()
        builder = (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer)
                   .public_key(public).serial_number(x509.random_serial_number())
                   .not_valid_before(now - timedelta(seconds=5))
                   .not_valid_after(now + timedelta(hours=1))
                   .add_extension(x509.BasicConstraints(ca=ca, path_length=0 if ca else None), True)
                   .add_extension(x509.KeyUsage(digital_signature=not ca, content_commitment=False,
                                  key_encipherment=False, data_encipherment=False, key_agreement=False,
                                  key_cert_sign=ca, crl_sign=ca, encipher_only=False, decipher_only=False), True)
                   .add_extension(x509.SubjectKeyIdentifier.from_public_key(public), False)
                   .add_extension(authority, False))
        if not ca:
            builder = (builder.add_extension(x509.ExtendedKeyUsage([role]), False)
                       .add_extension(x509.SubjectAlternativeName([x509.IPAddress(IPv4Address(HOST))]), False))
        return builder.sign(ca_key, hashes.SHA256())

    ca_bytes = certificate(issuer, ca_key).public_bytes(PEM)
    pins = {}
    for name in names:
        key = ec.generate_private_key(ec.SECP256R1())
        cert = certificate(_name(name), key, Usage.SERVER_AUTH if name in servers else Usage.CLIENT_AUTH)
        folder = directory / name
        _write(folder / "ca.pem", ca_bytes)
        _write(folder / "cert.pem", cert.public_bytes(PEM))
        _write(folder / "key.pem", key.private_bytes(PEM, serialization.PrivateFormat.PKCS8,
                                                      serialization.NoEncryption()))
        pins[name] = cert.fingerprint(hashes.SHA256()).hex()
    return pins


def _context(folder, server):
    _private(folder)
    for name in ("ca.pem", "cert.pem", "key.pem"):
        info = (folder / name).lstat()
        _require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                 and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.verify_flags |= ssl.VERIFY_X509_STRICT
    if server:
        ctx.num_tickets = 0
    else:
        ctx.check_hostname = True
    ctx.load_verify_locations(cafile=folder / "ca.pem")
    # The test generator creates only unencrypted private credentials. Never prompt.
    ctx.load_cert_chain(folder / "cert.pem", folder / "key.pem", password=b"")
    return ctx


def _remaining(deadline):
    remaining = deadline - time.monotonic()
    _require(remaining > 0)
    return remaining


def _read(tls, n, deadline):
    _require(0 < n <= LIMIT)
    data = bytearray()
    while len(data) < n:
        tls.settimeout(_remaining(deadline))
        part = tls.recv(n - len(data))
        _require(part)
        data.extend(part)
    return bytes(data)


def _unique(items):
    value = dict(items)
    _require(len(items) == len(value))
    return value


def _receive(tls, deadline):
    n = int.from_bytes(_read(tls, 4, deadline), "big")
    data = _read(tls, n, deadline).decode("utf-8")
    body = json.loads(data, object_pairs_hook=_unique, parse_constant=lambda _: _require(False))
    _require(type(body) is dict)
    return body


def _send(tls, body, deadline):
    _require(type(body) is dict)
    data = json.dumps(body, allow_nan=False, separators=(",", ":")).encode("utf-8")
    _require(len(data) <= LIMIT)
    tls.settimeout(_remaining(deadline))
    tls.sendall(len(data).to_bytes(4, "big") + data)


def request(directory: Path, server_pin: str, port: int, body: dict) -> dict:
    """No retry. HOLD includes uncertain outcomes after a lost response."""
    try:
        _require(type(port) is int and 0 < port <= 65535)
        ctx = _context(directory, False)
        deadline = time.monotonic() + TIMEOUT
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as conn:
            conn.settimeout(_remaining(deadline))
            conn.connect((HOST, port))
            conn.settimeout(_remaining(deadline))
            with ctx.wrap_socket(conn, server_hostname=HOST) as tls:
                _require(sha256(tls.getpeercert(binary_form=True)).hexdigest() == server_pin)
                _send(tls, body, deadline)
                return _receive(tls, deadline)
    except Exception:
        return {"error": "HOLD"}


def _stop(*_):
    raise SystemExit(0)


def serve(directory: Path, permitted: dict[str, str], dispatch, ready_pipe):
    """Run in a dedicated child process. Authenticate the caller before dispatch."""
    signal.signal(signal.SIGTERM, _stop)
    try:
        ctx = _context(directory, True)
        clients = {pin: name for name, pin in permitted.items()}
        _require(clients and len(clients) == len(permitted)
                 and all(re.fullmatch("[0-9a-f]{64}", pin) for pin in clients))
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind((HOST, 0))
            listener.listen(8)
            ready_pipe.send(listener.getsockname()[1])
            while True:
                conn, _ = listener.accept()
                try:
                    with conn:
                        deadline = time.monotonic() + TIMEOUT
                        conn.settimeout(_remaining(deadline))
                        with ctx.wrap_socket(conn, server_side=True) as tls:
                            who = clients[sha256(tls.getpeercert(binary_form=True)).hexdigest()]
                            try:
                                result = dispatch(who, _receive(tls, deadline))
                            except Exception:
                                result = {"error": "HOLD"}
                            _send(tls, result, deadline)
                except (OSError, KeyError, TypeError, ValueError, RecursionError):
                    continue
    except Exception:
        raise SystemExit(78) from None
    finally:
        ready_pipe.close()
