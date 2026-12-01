"""Local research validators and explicit operator coordination."""

from __future__ import annotations

import multiprocessing
from pathlib import Path
import secrets
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

from .codec import canonical, loads
from .crypto import DEFAULT_ALGORITHMS, OpenSSLCrypto
from .ledger import Ledger, PQ_ONLY_ALGORITHMS, _identifier, block_id, make_genesis, make_policy
from .node import NodeError, serve_node
from .wallet import new_keys, read_json, save_wallet, write_json

VALIDATORS = tuple(f"validator-{index}" for index in range(1, 5))
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
MEMBERSHIP_CHECKPOINT = "membership-checkpoint.json"
MEMBERSHIP_CONTROL_SCHEMA = 2


def initialize(directory: Path, *, pq_only: bool = False, validator_replacement: bool = False,
               validator_count: int = 4):
    if type(validator_count) is not int or validator_count not in (4, 7):
        raise NodeError("the local network requires four or seven validators")
    validators = tuple(f"validator-{index}" for index in range(1, validator_count + 1))
    root = Path(directory)
    if root.exists() and any(root.iterdir()):
        raise NodeError("choose a new or empty research directory; existing data is never reset")
    if root.is_symlink():
        raise NodeError("research directory must not be a symbolic link")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    root.chmod(0o700)
    crypto = OpenSSLCrypto()
    algorithms = PQ_ONLY_ALGORITHMS if pq_only else DEFAULT_ALGORITHMS
    wallets = {identity: new_keys(crypto, algorithms) for identity in ("alice", "bob", *validators)}
    genesis = make_genesis(
        {"alice": {"balance": 1000, "policy": make_policy(wallets["alice"].values())},
         "bob": {"balance": 0, "policy": make_policy(wallets["bob"].values())}},
        {identity: make_policy(wallets[identity].values()) for identity in validators},
        survivor_only_retirement=True, pq_only=pq_only, validator_replacement=validator_replacement)
    for identity, keys in wallets.items():
        save_wallet(root / "wallets" / f"{identity}.wallet.json", keys)
    write_json(root / "genesis.json", genesis)
    write_json(root / "control.json", {"schema": 1, "tokens": {
        identity: secrets.token_urlsafe(32) for identity in validators}})
    return Ledger(genesis, crypto=crypto).chain_id


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def request(url: str, route: str, *, token: str | None = None, data=None):
    if type(url) is not str:
        raise NodeError("endpoint must be a direct loopback HTTP origin")
    parsed = urlsplit(url)
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.username
            or parsed.password or parsed.path or parsed.query or parsed.fragment or not parsed.port):
        raise NodeError("endpoint must be a direct loopback HTTP origin")
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    body = None if data is None else canonical(data)
    call = Request(url + route, body, headers=headers, method="GET" if data is None else "POST")
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(call, timeout=15) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
            return loads(raw)
    except (HTTPError, URLError, TimeoutError, OSError) as error:
        # Headers and tokens never appear in public errors.
        raise NodeError("node request failed or proposal was rejected") from None


class LocalNetwork:
    """Start one Python process per genesis validator on loopback."""

    def __init__(self, directory: Path, *, base_port: int = 0):
        self.root = Path(directory).resolve()
        self.base_port = base_port
        chain = Ledger(read_json(self.root / "genesis.json"))
        self.validators = tuple(chain.state["validators"])
        self.membership = "validator_membership" in chain.genesis
        if base_port and not 1 <= base_port <= 65536 - len(self.validators):
            raise NodeError("base port and validator count exceed the port range")
        self.processes = {}
        self.endpoints = {}
        self.context = multiprocessing.get_context("spawn")

    def start_validator(self, validator):
        _identifier(validator, "validator")
        if ((not self.membership and validator not in self.validators)
                or validator in self.processes
                or (self.membership and validator not in read_json(self.root / "control.json")["tokens"])):
            raise NodeError("invalid validator start")
        ready = self.root / f".ready-{validator}-{secrets.token_hex(8)}.json"
        port = self.base_port + self.validators.index(validator) if self.base_port and validator in self.validators else 0
        role_root = self.root
        if self.membership and validator not in self.validators:
            roles = read_json(self.root / "local-member-paths.json")
            if type(roles) is not dict or type(roles.get(validator)) is not str:
                raise NodeError("the incoming validator has no attached local signer directory")
            role_root = Path(roles[validator])
            if not role_root.is_absolute() or role_root.is_symlink() or not role_root.is_dir():
                raise NodeError("the attached signer directory must be an absolute private path")
        process = self.context.Process(target=serve_node, args=(str(role_root), validator, port, str(ready)), daemon=True)
        process.start()
        self.processes[validator] = process
        deadline = time.monotonic() + 20
        try:
            while not ready.exists():
                if not process.is_alive():
                    raise NodeError("validator exited during startup; inspect its local storage")
                if time.monotonic() >= deadline:
                    raise NodeError("validator startup timed out")
                time.sleep(0.05)
            endpoint = read_json(ready)
            self.endpoints[validator] = endpoint["url"]
            write_json(self.root / "endpoints.json", self.endpoints, replace=True)
        except BaseException:
            self.stop_validator(validator)
            self.endpoints.pop(validator, None)
            raise
        finally:
            ready.unlink(missing_ok=True)

    def stop_validator(self, validator):
        process = self.processes.pop(validator)
        process.terminate()
        process.join(5)
        if process.is_alive():
            process.kill()
            process.join(5)

    def __enter__(self):
        try:
            roles = (read_json(self.root / "control.json")["tokens"] if self.membership else self.validators)
            for validator in roles:
                self.start_validator(validator)
            return self
        except Exception:
            self.close()
            raise

    def close(self):
        for validator in tuple(self.processes):
            self.stop_validator(validator)

    def __exit__(self, *_):
        self.close()


class Coordinator:
    """Operator proposes; validators independently execute, sign, and persist."""

    def __init__(self, directory: Path):
        self.root = Path(directory)
        self.genesis = read_json(self.root / "genesis.json")
        if "round_protocol" in self.genesis:
            raise NodeError("this chain requires the native round peer and cannot use coordinated signing")
        self.crypto = OpenSSLCrypto()
        genesis = Ledger(self.genesis, crypto=self.crypto)
        self.chain_id = genesis.chain_id
        self.validators = tuple(genesis.state["validators"])
        self.quorum = genesis.quorum
        self.membership = "validator_membership" in self.genesis
        self.control = self._control()

    def _checkpoint(self, anchor):
        if (type(anchor) is not dict or set(anchor) != {"schema", "chain_id", "height", "block_id"}
                or type(anchor["schema"]) is not int or anchor["schema"] != 1
                or type(anchor["height"]) is not int or not 1 <= anchor["height"] <= 10000
                or type(anchor["block_id"]) is not str):
            raise NodeError("invalid checkpoint for coordinator snapshot")
        if anchor["chain_id"] != self.chain_id:
            raise NodeError("retained checkpoint belongs to another genesis")
        return anchor

    def _control(self):
        control = read_json(self.root / "control.json")
        if (self.root / "control.json").stat().st_mode & 0o077:
            raise NodeError("control file must be private")
        if type(control) is not dict or type(control.get("schema")) is not int:
            raise NodeError("invalid local control schema")
        if self.membership and control["schema"] == MEMBERSHIP_CONTROL_SCHEMA:
            fields = {"schema", "tokens", "decommissioned"}
            decommissioned = control.get("decommissioned")
            if type(decommissioned) is not dict or not decommissioned:
                raise NodeError("decommissioned roles require retained certificate checkpoints")
        elif control["schema"] == 1:
            fields, decommissioned = {"schema", "tokens"}, {}
        else:
            raise NodeError("invalid local control schema")
        tokens = control.get("tokens")
        if (set(control) != fields or type(tokens) is not dict
                or not set(self.validators) <= (set(tokens) | set(decommissioned))
                or (not self.membership and set(tokens) != set(self.validators))
                or set(tokens) & set(decommissioned)
                or not self.quorum <= len(tokens) or len(tokens) + len(decommissioned) > 64
                or any(type(value) is not str or not value.isascii() or len(value) < 32
                       for value in tokens.values())):
            raise NodeError("invalid local control schema")
        for validator in set(tokens) | set(decommissioned):
            _identifier(validator, "validator")
        for retained in decommissioned.values():
            self._checkpoint(retained)
        return control

    def endpoints(self):
        data = read_json(self.root / "endpoints.json")
        if self.membership:
            self.control = self._control()
            retired = self.control.get("decommissioned", {})
            if type(data) is not dict or len(data) > 64:
                raise NodeError("configure the validator endpoints before coordinating")
            data = {role: url for role, url in data.items() if role not in retired}
            valid_roles = self.quorum <= len(data) and set(data) <= set(self.control["tokens"])
        else:
            valid_roles = type(data) is dict and set(data) == set(self.validators)
        if not valid_roles:
            raise NodeError("configure the validator endpoints before coordinating")
        for url in data.values():
            if type(url) is not str:
                raise NodeError("invalid validator endpoint")
            parsed = urlsplit(url)
            if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.username
                    or parsed.password or parsed.path or parsed.query or parsed.fragment or not parsed.port):
                raise NodeError("validator endpoints must be direct loopback HTTP origins")
        return data

    def _request(self, url, route, *, token=None, data=None):
        remote_markers = (self.root / "ceremony.json", self.root / "ssh-peers.json")
        if any(marker.exists() or marker.is_symlink() for marker in remote_markers):
            from .multihost import ssh_request
            return ssh_request(self.root, url, route, token=token, data=data)
        if data is None and token is None:
            return request(url, route)
        return request(url, route, token=token, data=data)

    def _status(self, validator, url):
        """Treat every endpoint response as untrusted, including its shape."""
        status = self._request(url, "/state")
        required = {"height", "chain_id", "tip", "validator", "state"}
        if (type(status) is not dict or not required <= set(status)
                or type(status["height"]) is not int or not 0 <= status["height"] <= 10000
                or type(status["chain_id"]) is not str or type(status["tip"]) is not str
                or status["validator"] != validator or type(status["state"]) is not dict):
            raise NodeError("invalid validator state response")
        return status

    @staticmethod
    def _matches(status, ledger):
        return (status["height"] == ledger.height and status["chain_id"] == ledger.chain_id
                and status["tip"] == ledger.tip and status["state"] == ledger.state)

    def snapshot(self, *, checkpoint=None):
        anchors = [] if checkpoint is None else [self._checkpoint(checkpoint)]
        local = self.root / MEMBERSHIP_CHECKPOINT
        if self.membership and (local.exists() or local.is_symlink()):
            anchors.append(self._checkpoint(read_json(local)))
        endpoints = self.endpoints()
        decommissioned = self.control.get("decommissioned", {})
        at_height = {}
        for role, anchor in decommissioned.items():
            anchors.append(anchor)
            at_height.setdefault(anchor["height"], set()).add(role)
        minimum = max((anchor["height"] for anchor in anchors), default=0)
        candidates = []
        for validator, url in endpoints.items():
            try:
                status = self._status(validator, url)
                if status["height"] >= minimum:
                    candidates.append((status["height"], validator, url, status))
            except (ValueError, KeyError, TypeError):
                continue
        for height, validator, url, status in sorted(candidates, reverse=True):
            try:
                ledger = Ledger(self.genesis, crypto=self.crypto)
                if status["chain_id"] != ledger.chain_id:
                    continue
                blocks, size = [], 0
                for index in range(1, height + 1):
                    block = self._request(url, f"/blocks/{index}")
                    size += len(canonical(block))
                    if size > MAX_ARCHIVE_BYTES:
                        raise NodeError("research archive exceeds 64 MiB; use a production storage adapter")
                    ledger.commit(block)
                    if any(index == anchor["height"] and ledger.tip != anchor["block_id"] for anchor in anchors):
                        raise NodeError("peer history does not extend the retained checkpoint")
                    if index in at_height and not at_height[index] <= set(ledger.state["retired_validators"]):
                        raise NodeError("the retained checkpoint does not retire the decommissioned role")
                    blocks.append(block)
                if not self._matches(status, ledger):
                    continue
                return ledger, blocks
            except (ValueError, KeyError, TypeError):
                continue
        if anchors:
            raise NodeError("no reachable node supplied history consistent with the retained checkpoint")
        raise NodeError("no reachable node supplied a valid chain from the pinned genesis")

    def synchronize(self, ledger=None, blocks=None):
        if ledger is None:
            ledger, blocks = self.snapshot()
        synced = {}
        active = set(ledger.state["validators"])
        retired = ledger.state.get("retired_validators", ())
        for validator, url in self.endpoints().items():
            if validator not in active and validator not in retired:
                continue
            try:
                status = self._status(validator, url)
                height = status["height"]
                if type(height) is not int or not 0 <= height <= ledger.height or status["chain_id"] != ledger.chain_id:
                    continue
                expected_tip = Ledger(self.genesis, crypto=self.crypto).tip if height == 0 else block_id(blocks[height - 1]["body"])
                if status["tip"] != expected_tip:
                    continue
                for block in blocks[height:]:
                    self._request(url, "/commit", token=self.control["tokens"][validator], data=block)
                final = self._status(validator, url)
                if self._matches(final, ledger) and validator in active:
                    synced[validator] = final
            except (ValueError, KeyError, TypeError):
                continue
        return synced

    def _pending_path(self, body):
        return self.root / "pending" / f"{body['height']}-{block_id(body)[:16]}.json"

    def _save_proposal(self, body):
        pending = self._pending_path(body)
        if pending.exists():
            if canonical(read_json(pending)) != canonical(body):
                raise NodeError("pending proposal name collides with different content")
        else:
            write_json(pending, body)
        return pending

    def _save_certificate(self, block, before):
        """Retain a verified certificate before requesting any remote commit."""
        pending = self._save_proposal(block["body"])
        certified = pending.with_name(pending.stem + "-certified.json")
        if certified.exists():
            retained = read_json(certified)
            checked = before.fork()
            checked.commit(retained)
            if canonical(retained["body"]) != canonical(block["body"]):
                raise NodeError("retained certificate conflicts with this proposal")
            return retained, certified
        write_json(certified, block)
        return block, certified

    def _receipt(self, block, committed, pending, certified):
        return {"height": block["body"]["height"], "block_id": block_id(block["body"]),
                "certificate_validators": sorted(block["certificate"]), "committed_nodes": sorted(committed),
                "delivery_complete": len(committed) == len(self.validators), "block": block,
                "pending_proposal": str(pending), "pending_certificate": str(certified)}

    def _deliver(self, block, before, blocks):
        checked = before.fork()
        checked.commit(block)
        block, certified = self._save_certificate(block, before)
        # The saved certificate may contain a different valid signer subset.
        # Its body is identical and is replayed independently before delivery.
        checked = before.fork()
        checked.commit(block)
        full_history = [*blocks, block]
        committed = self.synchronize(checked, full_history)
        return self._receipt(block, committed, self._pending_path(block["body"]), certified)

    def _coordinate(self, body, ledger, blocks):
        ledger.validate_proposal(body)
        pending = self.root / "pending" / f"{body['height']}-{block_id(body)[:16]}.json"
        self._save_proposal(body)
        self.synchronize(ledger, blocks)
        certificate = {}
        endpoints = self.endpoints()
        active = set(ledger.state["validators"])
        for validator, url in endpoints.items():
            if validator not in active:
                continue
            try:
                vote = self._request(url, "/vote", token=self.control["tokens"][validator], data=body)
                ledger.validate_vote(body, vote)
                if vote["validator"] != validator:
                    raise NodeError("endpoint returned another validator's vote")
                certificate[validator] = vote["signatures"]
            except (ValueError, KeyError, TypeError):
                continue
        if len(certificate) < ledger.quorum:
            required = "three" if ledger.quorum == 3 else str(ledger.quorum)
            raise NodeError(f"fewer than {required} valid validator votes; resume the exact saved proposal: {pending}")
        block = {"body": body, "certificate": certificate}
        return self._deliver(block, ledger, blocks)

    def submit(self, transaction):
        ledger, blocks = self.snapshot()
        body = ledger.prepare_block([transaction])
        return self._coordinate(body, ledger, blocks)

    def resume(self, pending_path, *, checkpoint=None, expected_proposal=None):
        """Resume exact signed material; never generate replacement signatures.

        Accepts a saved block proposal, certified block, or transaction envelope.
        Already-included material is checked against certified current history.
        """
        saved = read_json(Path(pending_path))
        if type(saved) is not dict:
            raise NodeError("invalid recovery artifact")
        ledger, blocks = self.snapshot(checkpoint=checkpoint) if checkpoint is not None else self.snapshot()
        certificate = None
        if set(saved) == {"body", "certificate"}:
            body, certificate = saved["body"], saved
        elif set(saved) == {"body", "signatures", "proof", "approvals"}:
            if expected_proposal is not None:
                raise NodeError("recovery requires the exact expected proposal or its certificate")
            matched = next((block for block in blocks
                            if any(canonical(item) == canonical(saved) for item in block["body"]["transactions"])), None)
            if matched is None:
                return self._coordinate(ledger.prepare_block([saved]), ledger, blocks)
            body = matched["body"]
        else:
            body = saved
        if expected_proposal is not None and canonical(body) != canonical(expected_proposal):
            raise NodeError("recovery artifact differs from the exact expected proposal")
        if type(body) is not dict or type(body.get("height")) is not int or not 1 <= body["height"] <= 10000:
            raise NodeError("invalid recovery proposal height")
        height = body["height"]
        if height <= ledger.height:
            known = blocks[height - 1]
            if canonical(body) != canonical(known["body"]):
                raise NodeError("recovery proposal conflicts with the verified ledger")
            before = Ledger(self.genesis, crypto=self.crypto)
            for prior in blocks[:height - 1]:
                before.commit(prior)
            if certificate is not None:
                before.fork().commit(certificate)
            retained, certified = self._save_certificate(known, before)
            committed = self.synchronize(ledger, blocks)
            return self._receipt(retained, committed, self._pending_path(body), certified)
        if height != ledger.height + 1:
            raise NodeError("recovery requires missing parent blocks before this proposal")
        if certificate is not None:
            return self._deliver(certificate, ledger, blocks)
        return self._coordinate(body, ledger, blocks)
