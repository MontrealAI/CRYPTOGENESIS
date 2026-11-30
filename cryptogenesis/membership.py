"""Prepare, install and attach an authorized fixed-size validator replacement."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import secrets
import stat
import sys

from .crypto import SUPPORTED_ALGORITHMS
from .custody import _pinned_arguments, load_pinned_history
from .governance import inspect_request, prepare_request
from .ledger import _identifier, make_policy
from .network import MEMBERSHIP_CHECKPOINT, MEMBERSHIP_CONTROL_SCHEMA, Coordinator
from .node import NodeError, Store
from .wallet import load_wallet, new_keys, read_json, save_wallet, write_json

SCHEMA = "cryptogenesis.membership-candidate.v1"


def _private(directory, *, create=False):
    if create:
        directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise NodeError("the role directory must be a private directory owned by its operator")
    return directory


def _wallet(directory, role):
    return directory / "wallets" / f"{role}.wallet.json"


def prepare(directory, ledger, outgoing, incoming, *, valid_for=20):
    """Generate independently held fresh keys and emit a detached public request."""
    state = ledger.state
    _identifier(incoming, "incoming validator")
    _identifier(outgoing, "outgoing validator")
    if ("validator_membership" not in ledger.genesis or outgoing not in state["validators"]
            or incoming in state["validators"] or incoming in state.get("retired_validators", ())
            or incoming in state["accounts"] or incoming == "governance"):
        raise NodeError("the proposed replacement identities are unavailable for this certified history")
    _private(directory, create=True)
    if any(directory.iterdir()):
        raise NodeError("prepare a replacement in a new empty private role directory")
    prior = state["validators"][outgoing]
    algorithms = [name for name in prior["keys"]
                  if SUPPORTED_ALGORITHMS[name].family not in state["retired_families"]]
    keys = new_keys(ledger.crypto, algorithms)
    policy = make_policy(keys.values(), threshold=prior["threshold"])
    request = prepare_request(ledger, "replace_validator",
                              {"outgoing": outgoing, "incoming": incoming, "policy": policy}, valid_for=valid_for)
    inspected = inspect_request(ledger, request)
    save_wallet(_wallet(directory, incoming), keys)
    write_json(directory / "candidate.json", {"schema": SCHEMA, "validator": incoming,
                                              "chain_id": ledger.chain_id, "request_id": inspected["request_id"]})
    write_json(directory / "control.json", {"schema": 1, "tokens": {incoming: secrets.token_urlsafe(32)}})
    write_json(directory / "public-request.json", request)
    return {"validator": incoming, "request_id": inspected["request_id"], "chain_id": ledger.chain_id}


def _candidate(directory, ledger):
    _private(directory)
    record = read_json(directory / "candidate.json")
    if (type(record) is not dict or set(record) != {"schema", "validator", "chain_id", "request_id"}
            or record["schema"] != SCHEMA or record["chain_id"] != ledger.chain_id):
        raise NodeError("candidate does not identify an incoming validator on this chain")
    return _identifier(record["validator"], "incoming validator")


def _token(directory, role):
    path = directory / "control.json"
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise NodeError("the candidate control file must be private")
    control = read_json(path)
    if (type(control) is not dict or set(control) != {"schema", "tokens"}
            or type(control["schema"]) is not int or control["schema"] != 1
            or type(control["tokens"]) is not dict or set(control["tokens"]) != {role}):
        raise NodeError("candidate control data must contain only the new role")
    token = control["tokens"][role]
    if type(token) is not str or not 32 <= len(token) <= 256 or not token.isascii() or any(
        not (char.isalnum() or char in "-_") for char in token
    ):
        raise NodeError("invalid private control token")
    return token


def install(directory, archive, expected_chain_id, expected_tip):
    """Install full certified history before the incoming role can open a signer."""
    ledger = load_pinned_history(archive, expected_chain_id, expected_tip)
    role = _candidate(directory, ledger)
    _token(directory, role)
    current = ledger.state["validators"].get(role)
    keys = load_wallet(_wallet(directory, role), ledger.crypto)
    if current is None or make_policy(keys.values(), threshold=current["threshold"]) != current:
        raise NodeError("archive does not certify this candidate and its exact current wallet")
    genesis_path = directory / "genesis.json"
    if genesis_path.exists():
        if read_json(genesis_path) != ledger.genesis:
            raise NodeError("refusing to overwrite the installed genesis")
    else:
        write_json(genesis_path, ledger.genesis)
    store = Store(directory / "nodes" / role, ledger.genesis, crypto=ledger.crypto)
    try:
        anchor = store.install_member(role, archive, expected_tip, keys)
    finally:
        store.close()
    marker = directory / "installed.json"
    if marker.exists():
        if read_json(marker) != anchor:
            raise NodeError("existing membership installation describes a different anchor")
    else:
        write_json(marker, anchor)
    return {"chain_id": ledger.chain_id, **anchor}


@contextmanager
def _configuration_lock(directory):
    path = directory / "local-member-config.lock"
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        information = os.fstat(descriptor)
        if not stat.S_ISREG(information.st_mode) or information.st_uid != os.getuid() or information.st_mode & 0o077:
            raise NodeError("membership configuration lock must be private")
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise NodeError("another operator is updating the local roster") from None
        yield
    finally:
        os.close(descriptor)


def _local_network(network):
    _private(network)
    if any((network / marker).exists() or (network / marker).is_symlink()
           for marker in ("ceremony.json", "ssh-peers.json")):
        raise NodeError("loopback roster changes require a local network, not an SSH ceremony")


def attach_loopback(network, directory, archive, expected_chain_id, expected_tip):
    """Update the test coordinator routes without opening the role's key files."""
    _local_network(network)
    ledger = load_pinned_history(archive, expected_chain_id, expected_tip)
    role = _candidate(directory, ledger)
    installed = read_json(directory / "installed.json")
    if installed != {"validator": role, "height": ledger.height, "tip": ledger.tip} or role not in ledger.state["validators"]:
        raise NodeError("attach a previously installed active role at the provided anchor")
    token = _token(directory, role)
    with _configuration_lock(network):
        coordinator = Coordinator(network)
        if not coordinator.membership or coordinator.chain_id != ledger.chain_id:
            raise NodeError("local network does not match the certified membership chain")
        anchor = {"schema": 1, "chain_id": ledger.chain_id, "height": ledger.height, "block_id": ledger.tip}
        current, _ = coordinator.snapshot(checkpoint=anchor)
        if role not in current.state["validators"]:
            raise NodeError("the installed role is not active at the local network's certified head")
        controls = coordinator.control
        path = network / "local-member-paths.json"
        roles = read_json(path) if path.exists() else {}
        location = os.fspath(directory.resolve(strict=True))
        if type(roles) is not dict or (role in roles and roles[role] != location):
            raise NodeError("refusing to repoint an existing signer directory")
        if role in controls["tokens"] and controls["tokens"][role] != token:
            raise NodeError("refusing to change an existing signer token")
        if token in {value for name, value in controls["tokens"].items() if role != name}:
            raise NodeError("candidate control token must be separate from incumbents")
        if len(controls["tokens"]) + len(controls.get("decommissioned", {})) >= 64 and role not in controls["tokens"]:
            raise NodeError("local route inventory is full")
        roles[role] = location
        controls["tokens"][role] = token
        # Retain a monotonic view of membership and publish the role route
        # before enabling its token. A crash before token publication grants
        # no new signing route.
        saved = network / MEMBERSHIP_CHECKPOINT
        if not saved.exists() or read_json(saved)["height"] < anchor["height"]:
            write_json(saved, anchor, replace=True)
        write_json(path, roles, replace=True)
        write_json(network / "control.json", controls, replace=True)
    return {"validator": role, "height": current.height, "chain_id": current.chain_id}


def decommission_loopback(network, role, archive, expected_chain_id, expected_tip):
    """Exclude a certified departed signer from restart without deleting storage."""
    _local_network(network)
    role = _identifier(role, "retired validator")
    ledger = load_pinned_history(archive, expected_chain_id, expected_tip)
    if role not in ledger.state.get("retired_validators", ()):
        raise NodeError("decommissioning requires a certified retired validator")
    with _configuration_lock(network):
        coordinator = Coordinator(network)
        if not coordinator.membership or coordinator.chain_id != ledger.chain_id:
            raise NodeError("local network does not match the certified membership chain")
        anchor = {"schema": 1, "chain_id": ledger.chain_id, "height": ledger.height, "block_id": ledger.tip}
        current, _ = coordinator.snapshot(checkpoint=anchor)
        state = current.state
        if role not in state["retired_validators"]:
            raise NodeError("the validator is not retired at the verified network head")
        prior = coordinator.control
        tokens = {name: token for name, token in prior["tokens"].items() if name != role}
        if not set(state["validators"]) <= set(tokens) & set(coordinator.endpoints()):
            raise NodeError("configure the complete active roster before decommissioning a role")
        decommissioned = dict(prior.get("decommissioned", {}))
        # Keep the original certificate pin on a repeated operator request.
        anchor = decommissioned.setdefault(role, anchor)
        write_json(network / "control.json", {"schema": MEMBERSHIP_CONTROL_SCHEMA, "tokens": tokens,
                                              "decommissioned": decommissioned}, replace=True)
    return {"validator": role, "decommissioned_at": anchor, "active_validators": sorted(state["validators"])}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    initialize = commands.add_parser("initialize-loopback", help="create a new opted-in valueless network")
    initialize.add_argument("--directory", required=True, type=Path)
    initialize.add_argument("--validators", type=int, choices=(4, 7), default=4)
    initialize.add_argument("--pq-only", action="store_true")
    for name in ("prepare", "install", "attach-loopback", "decommission-loopback"):
        item = commands.add_parser(name)
        _pinned_arguments(item)
        if name != "decommission-loopback":
            item.add_argument("--directory", required=True, type=Path)
        if name == "prepare":
            item.add_argument("--outgoing", required=True)
            item.add_argument("--incoming", required=True)
            item.add_argument("--valid-for", type=int, default=20)
        elif name in {"attach-loopback", "decommission-loopback"}:
            item.add_argument("--network", required=True, type=Path)
            if name == "decommission-loopback":
                item.add_argument("--validator", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "initialize-loopback":
            from .network import initialize as create_network
            result = {"chain_id": create_network(args.directory, pq_only=args.pq_only, validator_replacement=True,
                                                 validator_count=args.validators)}
        elif args.command == "prepare":
            ledger = load_pinned_history(args.archive, args.expected_chain_id, args.expected_tip)
            result = prepare(args.directory, ledger, args.outgoing, args.incoming, valid_for=args.valid_for)
        elif args.command == "install":
            result = install(args.directory, args.archive, args.expected_chain_id, args.expected_tip)
        elif args.command == "attach-loopback":
            result = attach_loopback(args.network, args.directory, args.archive, args.expected_chain_id, args.expected_tip)
        else:
            result = decommission_loopback(args.network, args.validator, args.archive,
                                           args.expected_chain_id, args.expected_tip)
    except (OSError, ValueError) as error:
        print(f"Validator membership stopped: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
