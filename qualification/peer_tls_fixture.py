"""Disposable certificate ceremony for the native peer qualification."""

from dataclasses import dataclass, field, replace
from pathlib import Path
import subprocess

from cryptogenesis.ledger import _identifier
from cryptogenesis.peer_tls import Credentials, Endpoint, PeerClient, PeerTLSServer, certificate_pin


OBSERVER = "transport-observer"
UNLISTED = "transport-unlisted"


def _openssl(*arguments):
    subprocess.run(("openssl", *arguments), capture_output=True, check=True, timeout=15)


@dataclass(frozen=True)
class RoleTransport:
    credentials: Credentials
    endpoints: dict
    allowed_clients: tuple

    def client(self):
        return PeerClient(self.credentials)

    def server(self, reservation, handler):
        return PeerTLSServer(reservation, handler, self.credentials, self.allowed_clients)


@dataclass(frozen=True)
class LabTransport:
    credentials: dict
    endpoints: dict
    allowed_clients: tuple
    replacement_credentials: dict = field(default_factory=dict)

    def role(self, identity):
        return RoleTransport(self.credentials[identity], self.endpoints, self.allowed_clients)

    def client(self, identity):
        return self.role(identity).client()

    def server(self, identity, reservation, handler):
        return self.role(identity).server(reservation, handler)


def lab_transport(root, endpoints, *, renew=(), enrolled_csrs=None):
    """Issue fixture leaves. Return only each role's own key to its peer process."""
    root = Path(root).resolve()
    enrolled_csrs = enrolled_csrs or {}
    if (not endpoints or {OBSERVER, UNLISTED}.intersection(endpoints)
            or len(set(renew)) != len(renew) or set(renew) - endpoints.keys()
            or enrolled_csrs.keys() - endpoints.keys() or enrolled_csrs.keys() & set(renew)):
        raise ValueError("invalid TLS fixture identities")
    for name in endpoints:
        _identifier(name, "fixture transport role")
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    ca, ca_key = root / "ca.pem", root / "ca-key.pem"
    _openssl("req", "-new", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-noenc",
             "-subj", "/CN=CRYPTOGENESIS disposable peer CA", "-days", "2", "-keyout", str(ca_key),
             "-out", str(ca), "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
             "-addext", "keyUsage=critical,keyCertSign,cRLSign")
    keys, pins, hosts, replacements = {}, {}, {}, {}
    issuing = [(name, root, False) for name in (*endpoints, OBSERVER, UNLISTED)]
    if renew:
        replacement_root = root / "replacement"
        replacement_root.mkdir(mode=0o700)
        issuing.extend((name, replacement_root, True) for name in renew)
    for serial, (name, directory, replacement) in enumerate(issuing, start=1):
        hostname = f"{name}.cryptogenesis.test"
        key, pem = directory / f"{name}-key.pem", directory / f"{name}.pem"
        request, extensions = directory / f"{name}.csr", directory / f"{name}.ext"
        extensions.write_text(
            "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
            f"extendedKeyUsage=serverAuth,clientAuth\nsubjectAltName=DNS:{hostname}\n", encoding="ascii"
        )
        supplied = enrolled_csrs.get(name)
        if supplied is None:
            _openssl("req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-noenc",
                     "-subj", f"/CN={hostname}", "-keyout", str(key), "-out", str(request))
            key.chmod(0o600)
        else:
            request = supplied
            key = supplied.parent / "peer-key.pem"
        _openssl("x509", "-req", "-in", str(request), "-CA", str(ca), "-CAkey", str(ca_key),
                 "-set_serial", str(serial), "-days", "2", "-extfile", str(extensions), "-out", str(pem))
        credentials = Credentials(ca, pem, key)
        if replacement:
            replacements[name] = credentials
        else:
            keys[name] = credentials
            pins[name] = certificate_pin(pem)
            hosts[name] = hostname
        if supplied is None:
            request.unlink()
        extensions.unlink()
    ca_key.unlink()
    remotes = {}
    for name, endpoint in endpoints.items():
        address, port = ("127.0.0.1", endpoint) if type(endpoint) is int else endpoint
        remotes[name] = Endpoint(address, port, hosts[name], pins[name])
    return LabTransport(keys, remotes, tuple(pins[name] for name in (*endpoints, OBSERVER)), replacements)


def transport_checks(transport, identity, cleartext_fetch):
    endpoint = transport.endpoints[identity]
    official = transport.client(OBSERVER)
    return {
        "pinned_tls_peer_responds": type(official.fetch(endpoint, "/messages")) is list,
        "cleartext_rejected": cleartext_fetch(endpoint.port, "/messages") is None,
        "unlisted_same_ca_client_rejected": transport.client(UNLISTED).fetch(endpoint, "/messages") is None,
        "wrong_server_leaf_rejected": official.fetch(replace(endpoint, pin="0" * 64), "/messages") is None,
        "wrong_server_name_rejected": official.fetch(
            replace(endpoint, name="other-role.cryptogenesis.test"), "/messages") is None,
    }
