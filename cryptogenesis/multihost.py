"""Prepare and connect a valueless GENESIS testnet over pinned SSH forwards."""

from __future__ import annotations

import argparse
import base64
import binascii
from contextlib import ExitStack
import fcntl
from hashlib import sha256
import http.client
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import selectors
import signal
import stat
import subprocess
import sys
import tempfile
import time

from .codec import MAX_BYTES, MAX_INT, canonical, loads
from .crypto import DEFAULT_ALGORITHMS, OpenSSLCrypto
from .ledger import Ledger, PQ_ONLY_ALGORITHMS, make_genesis, make_policy
from .node import NodeError, serve_node
from .wallet import load_wallet, new_keys, read_json, save_wallet, sign_message, write_json

ROLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}\Z")
USER = re.compile(r"[a-zA-Z_][a-zA-Z0-9_-]{0,31}\Z")
HOST = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}\Z")
TOKEN = re.compile(r"[A-Za-z0-9_-]{32,256}\Z")
REGISTRATION_SCHEMA = "cryptogenesis.validator-registration.v1"
PEERS_SCHEMA = "cryptogenesis.ssh-peers.v1"
SESSION_SCHEMA = "cryptogenesis.ssh-session.v1"
SSH_TIMEOUT_SECONDS = 12
MAX_WIRE_RESPONSE = MAX_BYTES + 64 * 1024
REGISTRATION_DOMAIN = b"CRYPTOGENESIS/validator-registration/v1\x00"
SSH_ROUTE = re.compile(r"/(?:state|blocks/(?:[1-9][0-9]{0,3}|10000)|vote|commit|pending-vote)\Z")


def _private_directory(path: Path, *, create: bool = False):
    if create:
        path.mkdir(parents=True, mode=0o700, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise NodeError("the working directory must be owned by the operator and private")
    if create and any(path.iterdir()):
        raise NodeError("choose a new or empty working directory")


def _private_file(path: Path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise NodeError("the input must be a private regular file owned by the operator")


def _fields(value, names, description):
    if type(value) is not dict or set(value) != set(names):
        raise NodeError(f"invalid {description}")
    return value


def _validate_port(port):
    if type(port) is not int or not 1 <= port <= 65535:
        raise NodeError("expected a TCP port between 1 and 65535")
    return port


def _validate_role(role):
    if type(role) is not str or ROLE.fullmatch(role) is None:
        raise NodeError("invalid validator role for deployment")
    return role


def _registration(path, backend=None):
    data = _fields(read_json(path), ("schema", "validator", "port", "policy", "signatures"),
                   "validator registration")
    if data["schema"] != REGISTRATION_SCHEMA:
        raise NodeError("unsupported validator registration")
    _validate_role(data["validator"])
    _validate_port(data["port"])
    backend = backend or OpenSSLCrypto()
    keys = _fields(data["policy"], ("keys", "threshold", "version"), "registration policy")["keys"]
    if type(keys) is not dict or not 1 <= len(keys) <= 4:
        raise NodeError("invalid validator registration keys")
    signatures = _fields(data["signatures"], keys, "registration possession proofs")
    body = {key: value for key, value in data.items() if key != "signatures"}
    message = REGISTRATION_DOMAIN + canonical(body)
    for algorithm, public in keys.items():
        if not backend.verify(algorithm, public, signatures[algorithm], message):
            raise NodeError("validator registration proof of possession is invalid")
    return data


def prepare_validator(directory: Path, role: str, port: int, *, pq_only: bool = False):
    """Generate one validator's keys and token in its own protected directory."""
    _validate_role(role)
    _validate_port(port)
    _private_directory(directory, create=True)
    crypto = OpenSSLCrypto()
    keys = new_keys(crypto, PQ_ONLY_ALGORITHMS if pq_only else DEFAULT_ALGORITHMS)
    save_wallet(directory / "wallets" / f"{role}.wallet.json", keys)
    write_json(directory / "control.json", {"schema": 1, "tokens": {role: secrets.token_urlsafe(32)}})
    registration = {
        "schema": REGISTRATION_SCHEMA,
        "validator": role,
        "port": port,
        "policy": make_policy(keys.values()),
    }
    message = REGISTRATION_DOMAIN + canonical(registration)
    registration["signatures"] = sign_message(crypto, keys, message)
    write_json(directory / "registration.json", registration)
    return registration


def assemble(directory: Path, registrations: list[Path], *,
             name: str = "CRYPTOGENESIS valueless multi-host testnet", alice_balance: int = 1000,
             bob_balance: int = 0, research_reserve: bool = False, pq_only: bool = False):
    """Commit independently generated public validator policies to one genesis."""
    if type(name) is not str or not 1 <= len(name) <= 128:
        raise NodeError("provide a network name between 1 and 128 characters")
    balances = {"alice": alice_balance, "bob": bob_balance}
    if any(type(value) is not int or not 0 <= value <= MAX_INT for value in balances.values()):
        raise NodeError("initial test allocations must be nonnegative integers")
    if sum(balances.values()) > MAX_INT:
        raise NodeError("initial test allocation exceeds the chain supply bound")
    crypto = OpenSSLCrypto()
    enrolled = [_registration(path, crypto) for path in registrations]
    policies = {registration["validator"]: registration["policy"] for registration in enrolled}
    if len(policies) != len(enrolled):
        raise NodeError("duplicate validator role in ceremony")
    ports = {registration["port"] for registration in enrolled}
    if len(ports) != len(enrolled):
        raise NodeError("assign a distinct node RPC port to each validator")
    algorithms = PQ_ONLY_ALGORITHMS if pq_only else DEFAULT_ALGORITHMS
    wallets = {actor: new_keys(crypto, algorithms) for actor in balances}
    genesis = make_genesis(
        {actor: {"balance": balances[actor], "policy": make_policy(keys.values())}
         for actor, keys in wallets.items()},
        policies,
        name,
        survivor_only_retirement=True, research_reserve=research_reserve, pq_only=pq_only,
    )
    ledger = Ledger(genesis, crypto=crypto)
    _private_directory(directory, create=True)
    write_json(directory / "genesis.json", genesis)
    for actor, keys in wallets.items():
        save_wallet(directory / "wallets" / f"{actor}.wallet.json", keys)
    manifest = {
        "chain_id": ledger.chain_id,
        "ports": {entry["validator"]: entry["port"] for entry in enrolled},
        "scope": "valueless testnet",
    }
    write_json(directory / "ceremony.json", manifest)
    return manifest


def install(directory: Path, genesis_file: Path, expected_chain_id: str):
    """Install a public genesis verified against its separately pinned chain ID."""
    _private_directory(directory)
    registration = _registration(directory / "registration.json")
    genesis = read_json(genesis_file)
    ledger = Ledger(genesis)
    if ledger.chain_id != expected_chain_id:
        raise NodeError("genesis does not match the independently pinned chain ID")
    role = registration["validator"]
    if ledger.state["validators"].get(role) != registration["policy"]:
        raise NodeError("genesis validator policy does not match the local registration")
    keys = load_wallet(directory / "wallets" / f"{role}.wallet.json", ledger.crypto)
    if make_policy(keys.values()) != registration["policy"]:
        raise NodeError("local validator wallet does not match the registered public policy")
    destination = directory / "genesis.json"
    if destination.exists():
        if read_json(destination) != genesis:
            raise NodeError("existing node genesis differs from the pinned document")
    else:
        write_json(destination, genesis)
    return {"chain_id": ledger.chain_id, "validator": role, "port": registration["port"]}


def _host_key(value):
    if type(value) is not str:
        raise NodeError("expected an independently verified Ed25519 SSH host key")
    parts = value.split(" ")
    if len(parts) != 2 or parts[0] != "ssh-ed25519":
        raise NodeError("expected a bare ssh-ed25519 host key without a comment")
    try:
        raw = base64.b64decode(parts[1], validate=True)
    except (ValueError, binascii.Error):
        raise NodeError("invalid SSH host-key encoding") from None
    prefix = b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20"
    if base64.b64encode(raw).decode("ascii") != parts[1] or not raw.startswith(prefix) or len(raw) != len(prefix) + 32:
        raise NodeError("invalid Ed25519 SSH host key")
    return value


def _host(value):
    if type(value) is not str:
        raise NodeError("expected a host name or IP address")
    if ":" in value:
        try:
            return str(ipaddress.IPv6Address(value))
        except ValueError:
            raise NodeError("invalid SSH host address") from None
    if HOST.fullmatch(value) is None:
        raise NodeError("invalid SSH host name")
    return value


def _peers(data, ceremony):
    _fields(data, ("schema", "chain_id", "peers"), "SSH peer manifest")
    if data["schema"] != PEERS_SCHEMA or data["chain_id"] != ceremony["chain_id"]:
        raise NodeError("SSH peer manifest does not match this ceremony")
    peers = _fields(data["peers"], ceremony["ports"], "SSH peer roles")
    seen_keys = set()
    for role, peer in peers.items():
        _validate_role(role)
        _fields(peer, ("host", "ssh_port", "user", "host_key", "rpc_port"), "SSH peer")
        _host(peer["host"])
        _validate_port(peer["ssh_port"])
        if _validate_port(peer["rpc_port"]) != ceremony["ports"][role]:
            raise NodeError("peer port disagrees with the public validator registration")
        if type(peer["user"]) is not str or USER.fullmatch(peer["user"]) is None:
            raise NodeError("invalid SSH login name")
        key = _host_key(peer["host_key"])
        if key in seen_keys:
            raise NodeError("use a distinct SSH host identity for each validator")
        seen_keys.add(key)
    return peers


def _ceremony(directory):
    ceremony = _fields(read_json(directory / "ceremony.json"), ("chain_id", "ports", "scope"), "ceremony")
    ledger = Ledger(read_json(directory / "genesis.json"))
    if ceremony["chain_id"] != ledger.chain_id or ceremony["scope"] != "valueless testnet":
        raise NodeError("ceremony does not match the installed valueless genesis")
    ports = _fields(ceremony["ports"], ledger.state["validators"], "ceremony ports")
    if len({_validate_port(port) for port in ports.values()}) != len(ports):
        raise NodeError("ceremony requires distinct validator ports")
    return ceremony


def configure(directory: Path, manifest: Path, controls: list[Path]):
    """Combine role-specific transport tokens in the coordinator's private directory."""
    _private_directory(directory)
    ceremony = _ceremony(directory)
    document = read_json(manifest)
    peers = _peers(document, ceremony)
    tokens = {}
    for path in controls:
        _private_file(path)
        control = _fields(read_json(path), ("schema", "tokens"), "validator control file")
        if type(control["schema"]) is not int or control["schema"] != 1:
            raise NodeError("invalid validator control version")
        values = control["tokens"]
        if type(values) is not dict or len(values) != 1:
            raise NodeError("each supplied file must contain exactly one validator token")
        (role, token), = values.items()
        if role not in peers or role in tokens or token in tokens.values():
            raise NodeError("duplicate or unknown validator control role or token")
        if type(token) is not str or TOKEN.fullmatch(token) is None:
            raise NodeError("invalid validator control token")
        tokens[role] = token
    if set(tokens) != set(peers):
        raise NodeError("a private token file is required for each validator")
    files = {
        # Publish the SSH requirement first. A partial configuration must
        # never fall back to sending bearer tokens on coordinator TCP ports.
        "ssh-peers.json": document,
        "control.json": {"schema": 1, "tokens": tokens},
        "endpoints.json": {role: _endpoint(peer["rpc_port"]) for role, peer in peers.items()},
    }
    missing = []
    for filename, data in files.items():
        path = directory / filename
        if path.exists() or path.is_symlink():
            _private_file(path)
            if read_json(path) != data:
                raise NodeError("existing transport configuration differs from the requested configuration")
        else:
            missing.append((path, data))
    for path, data in missing:
        write_json(path, data)
    return {"chain_id": ceremony["chain_id"], "validators": sorted(peers)}


def _endpoint(port):
    return f"http://127.0.0.1:{port}"


class _BufferSocket:
    """Give the standard HTTP response parser a bounded byte buffer."""

    def __init__(self, buffer):
        self.buffer = buffer

    def makefile(self, _mode):
        return io.BytesIO(self.buffer)


def _check_session_lock(directory):
    lock_path = directory / ".ssh-session.lock"
    _private_file(lock_path)
    with lock_path.open("rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return
    raise NodeError("no active authenticated validator SSH session")


def _bounded_exchange(command, request_data):
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        request = memoryview(request_data)
        response = bytearray()
        deadline = time.monotonic() + SSH_TIMEOUT_SECONDS
        with selectors.DefaultSelector() as selector:
            os.set_blocking(process.stdin.fileno(), False)
            os.set_blocking(process.stdout.fileno(), False)
            selector.register(process.stdin, selectors.EVENT_WRITE)
            selector.register(process.stdout, selectors.EVENT_READ)
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise NodeError("SSH request timed out")
                for event, _ in selector.select(remaining):
                    stream = event.fileobj
                    if stream is process.stdin:
                        try:
                            request = request[os.write(stream.fileno(), request[:65536]):]
                        except BlockingIOError:
                            continue
                        except BrokenPipeError:
                            request = request[len(request):]
                        if not request:
                            selector.unregister(stream)
                            stream.close()
                    else:
                        try:
                            chunk = os.read(stream.fileno(), 65536)
                        except BlockingIOError:
                            continue
                        if not chunk:
                            selector.unregister(stream)
                        response.extend(chunk)
                        if len(response) > MAX_WIRE_RESPONSE:
                            raise NodeError("SSH response exceeds the permitted size")
        if process.wait(timeout=max(0, deadline - time.monotonic())) != 0:
            raise NodeError("SSH connection or pinned host authentication failed")
        return response
    except (OSError, subprocess.TimeoutExpired):
        raise NodeError("SSH validator request did not complete") from None
    finally:
        _stop(process)
        process.stdin.close()
        process.stdout.close()


def _transport_request(peer, role, identity, known_hosts, route, *, token=None, data=None):
    if type(route) is not str or SSH_ROUTE.fullmatch(route) is None:
        raise NodeError("unsupported validator route for the SSH profile")
    if token is not None and (type(token) is not str or TOKEN.fullmatch(token) is None):
        raise NodeError("invalid validator control token")
    port = _validate_port(peer["rpc_port"])
    payload = b"" if data is None else canonical(data)
    method = "GET" if data is None else "POST"
    headers = [f"{method} {route} HTTP/1.1", f"Host: 127.0.0.1:{port}", "Connection: close",
               "Content-Type: application/json", f"Content-Length: {len(payload)}"]
    if token is not None:
        headers.append("Authorization: Bearer " + token)
    wire = ("\r\n".join(headers) + "\r\n\r\n").encode("ascii") + payload
    response = _bounded_exchange(_ssh_argv(peer, _alias(role), known_hosts, identity), wire)
    try:
        with http.client.HTTPResponse(_BufferSocket(response)) as parsed:
            parsed.begin()
            if parsed.status != 200:
                raise NodeError("validator operation rejected or unavailable over SSH")
            lengths = parsed.headers.get_all("Content-Length", [])
            if (len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit()
                    or len(lengths[0]) > 10 or not 0 < int(lengths[0]) <= MAX_BYTES
                    or parsed.headers.get_all("Content-Type", []) != ["application/json"]
                    or "Transfer-Encoding" in parsed.headers):
                raise NodeError("unexpected SSH validator response metadata")
            return loads(parsed.read())
    except http.client.HTTPException:
        raise NodeError("invalid response from forwarded validator") from None


def ssh_request(directory, url, route, *, token=None, data=None):
    """Issue a bounded RPC through one pinned OpenSSH direct channel."""
    try:
        _check_session_lock(directory)
        transport = directory / "ssh-session.json"
        _private_file(transport)
        session = _fields(read_json(transport), ("schema", "identity", "known_hosts", "peers"), "SSH session")
        if session["schema"] != SESSION_SCHEMA or type(session["peers"]) is not dict:
            raise NodeError("invalid local SSH session")
        identity, known_hosts = Path(session["identity"]), Path(session["known_hosts"])
        if not identity.is_absolute() or not known_hosts.is_absolute():
            raise NodeError("SSH credential and host pin files must be absolute paths")
        _private_file(identity)
        _private_directory(known_hosts.parent)
        _private_file(known_hosts)
        entry = _fields(session["peers"][url], ("role", "peer"), "SSH session endpoint")
    except (OSError, KeyError, TypeError):
        raise NodeError("no active authenticated validator SSH session") from None
    return _transport_request(entry["peer"], entry["role"], identity, known_hosts,
                              route, token=token, data=data)


def _alias(role):
    return "cryptogenesis-" + sha256(role.encode("ascii")).hexdigest()[:24]


def _ssh_argv(peer, host_alias, known_hosts, identity):
    options = {
        "BatchMode": "yes",
        "StrictHostKeyChecking": "yes",
        "UserKnownHostsFile": os.fspath(known_hosts),
        "GlobalKnownHostsFile": "/dev/null",
        "KnownHostsCommand": "none",
        "HostKeyAlias": host_alias,
        "HostKeyAlgorithms": "ssh-ed25519",
        "UpdateHostKeys": "no",
        "ExitOnForwardFailure": "yes",
        "IdentityAgent": "none",
        "IdentitiesOnly": "yes",
        "ForwardAgent": "no",
        "PasswordAuthentication": "no",
        "KbdInteractiveAuthentication": "no",
        "ServerAliveInterval": "5",
        "ServerAliveCountMax": "2",
        "ConnectTimeout": "8",
    }
    command = ["ssh", "-F", "/dev/null", "-T", "-i", os.fspath(identity)]
    for name, value in options.items():
        command.extend(("-o", f"{name}={value}"))
    command.extend(("-W", f"127.0.0.1:{peer['rpc_port']}", "-p", str(peer["ssh_port"]),
                    "--", f"{peer['user']}@{_host(peer['host'])}"))
    return command


def _stop(process):
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


class TunnelNetwork:
    """Publish SSH direct-channel configuration after checking every pinned node."""

    def __init__(self, directory: Path, identity: Path, *, allow_quorum_start: bool = False):
        directory = directory.absolute()
        identity = identity.absolute()
        _private_directory(directory)
        _private_file(identity)
        self.directory = directory
        self.identity = identity
        self.ceremony = _ceremony(directory)
        self.peers = _peers(read_json(directory / "ssh-peers.json"), self.ceremony)
        self.required_peers = (2 * len(self.peers)) // 3 + 1 if allow_quorum_start else len(self.peers)
        self.stack = ExitStack()
        self.verified_roles = []

    def __enter__(self):
        session = self.directory / "ssh-session.json"
        self.verified_roles = []
        try:
            lock_path = self.directory / ".ssh-session.lock"
            descriptor = os.open(lock_path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
            lock = self.stack.enter_context(os.fdopen(descriptor, "a+b"))
            _private_file(lock_path)
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise NodeError("an SSH session already holds this coordinator") from None
            session.unlink(missing_ok=True)
            self.stack.callback(session.unlink, missing_ok=True)
            private = Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="cg-ssh-")))
            known_hosts = private / "known_hosts"
            descriptor = os.open(known_hosts, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(descriptor, "w", encoding="ascii") as stream:
                for role, peer in self.peers.items():
                    stream.write(f"{_alias(role)} {peer['host_key']}\n")
            endpoints = {}
            for role, peer in self.peers.items():
                endpoints[_endpoint(peer["rpc_port"])] = {"role": role, "peer": peer}
                try:
                    state = _transport_request(peer, role, self.identity, known_hosts, "/state")
                except NodeError as exc:
                    if self.required_peers == len(self.peers):
                        raise NodeError(f"SSH validation failed for {role}: {exc}") from None
                    continue
                if (type(state) is not dict or state.get("validator") != role
                        or state.get("chain_id") != self.ceremony["chain_id"]):
                    raise NodeError("forwarded node does not match the pinned role and genesis")
                self.verified_roles.append(role)
            if len(self.verified_roles) < self.required_peers:
                raise NodeError(f"fewer than {self.required_peers} pinned validators passed SSH preflight")
            write_json(session, {"schema": SESSION_SCHEMA, "identity": os.fspath(self.identity),
                                 "known_hosts": os.fspath(known_hosts), "peers": endpoints})
            return self
        except BaseException:
            self.stack.close()
            raise

    def __exit__(self, *exc):
        return self.stack.__exit__(*exc)


def _interrupt(_signum, _frame):
    raise KeyboardInterrupt()


def snapshot(directory: Path, output: Path):
    """Export only the independently replayed public archive from a pinned network."""
    from .archive import write_archive
    from .network import Coordinator

    ledger, blocks = Coordinator(directory).snapshot()
    write_archive(output, ledger.genesis, blocks)
    return {"chain_id": ledger.chain_id, "height": ledger.height, "tip": ledger.tip}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare-validator", help="generate one private validator role and public registration")
    prepare.add_argument("--validator", required=True)
    prepare.add_argument("--port", type=int, required=True)
    prepare.add_argument("--pq-only", action="store_true",
                         help="generate exactly the ML-DSA and SLH-DSA genesis keys")
    collect = commands.add_parser("assemble", help="assemble a valueless genesis from public registrations")
    collect.add_argument("--registration", action="append", type=Path, required=True)
    collect.add_argument("--name", default="CRYPTOGENESIS valueless multi-host testnet")
    collect.add_argument("--alice-balance", type=int, default=1000)
    collect.add_argument("--bob-balance", type=int, default=0)
    profiles = collect.add_mutually_exclusive_group()
    profiles.add_argument("--research-reserve", action="store_true",
                          help="enable the isolated classical reserve experiment on a new valueless genesis")
    profiles.add_argument("--pq-only", action="store_true",
                          help="use the valueless genesis requiring exactly ML-DSA and SLH-DSA")
    enroll = commands.add_parser("install", help="verify public genesis against the independently obtained chain ID")
    enroll.add_argument("--genesis", type=Path, required=True)
    enroll.add_argument("--expected-chain-id", required=True)
    config = commands.add_parser("configure", help="install pinned SSH endpoints and locally received control files")
    config.add_argument("--manifest", type=Path, required=True)
    config.add_argument("--control", action="append", type=Path, required=True)
    serve = commands.add_parser("serve", help="serve the installed validator on loopback")
    tunnel = commands.add_parser("tunnel", help="establish authenticated private forwards for normal coordinator commands")
    tunnel.add_argument("--identity", type=Path, required=True)
    tunnel.add_argument("--allow-quorum-start", action="store_true",
                        help="allow a standby to start with a verified quorum of the configured peers")
    archive = commands.add_parser("snapshot", help="export a verified public archive")
    archive.add_argument("--output", type=Path, required=True)
    for command in (prepare, collect, enroll, config, serve, tunnel, archive):
        command.add_argument("--directory", type=Path, required=True)
    arguments = parser.parse_args(argv)
    directory = arguments.directory
    try:
        if arguments.command == "prepare-validator":
            result = prepare_validator(directory, arguments.validator, arguments.port, pq_only=arguments.pq_only)
        elif arguments.command == "assemble":
            result = assemble(directory, arguments.registration, name=arguments.name,
                              alice_balance=arguments.alice_balance, bob_balance=arguments.bob_balance,
                              research_reserve=arguments.research_reserve, pq_only=arguments.pq_only)
        elif arguments.command == "install":
            result = install(directory, arguments.genesis, arguments.expected_chain_id)
        elif arguments.command == "configure":
            result = configure(directory, arguments.manifest, arguments.control)
        elif arguments.command == "snapshot":
            result = snapshot(directory, arguments.output)
        elif arguments.command == "serve":
            _private_directory(directory)
            registration = _registration(directory / "registration.json")
            serve_node(os.fspath(directory), registration["validator"], registration["port"])
            return 0
        else:
            signal.signal(signal.SIGTERM, _interrupt)
            with TunnelNetwork(directory, arguments.identity,
                               allow_quorum_start=arguments.allow_quorum_start) as network:
                print(json.dumps({"status": "connected", "chain_id": network.ceremony["chain_id"],
                                  "validators": sorted(network.peers),
                                  "preflight_verified": sorted(network.verified_roles)}), flush=True)
                while True:
                    signal.pause()
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError) as exc:
        print(f"CRYPTOGENESIS: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
