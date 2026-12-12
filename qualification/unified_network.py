"""Run the restored-reserve ledger through native peers on disposable loopback."""

from base64 import b64decode, b64encode
from contextlib import ExitStack, contextmanager, suppress
from functools import lru_cache
import multiprocessing
import os
from pathlib import Path
import socket
import sqlite3
from tempfile import TemporaryDirectory, TemporaryFile
from threading import Thread
import time

from cryptogenesis import archive
from cryptogenesis.codec import MAX_BYTES, canonical
from cryptogenesis.crypto import KeyPair, OpenSSLCrypto
from cryptogenesis.financial_gate import AuthorizedActivation
from cryptogenesis.ledger import (
    COMMITTEE_TEST_PROFILE, EXPANDED_TEST_ROUND_BYTES, LedgerError, NATIVE_ROUND_PROFILES, SUSTAINED_ROUND_PROFILE,
    _identifier, _integer, _object, block_id,
)
from cryptogenesis.wallet import _read_regular, load_wallet, read_json, save_wallet, write_json

from . import versioned_seals
from .chained_peer import SEAL_FORMAT, verify_seal
from .distributed_peer import Peer, _Handler, _Server, check_packet, get_peer_value, leader
from .native_signer import DeviceKey, load_devices
from .peer_tls_fixture import OBSERVER, lab_transport
from .restored_pq import RestoredCrypto
from .unified_rules import Routes, StandardNativeLedger, StandardNativeStore, UnifiedLedger, UnifiedStore, live_intents


WORKER_TIMEOUT = 150
ROUND_WAIT = 7.0
INTERRUPTED = 81
GOVERNED_SEAL_FORMAT = "cryptogenesis.governed-live-seal.v1"
SUSTAINED_SEAL_FORMAT = "cryptogenesis.governed-live-seal.v2"


def read_retained_seal(root, height, *, max_bytes=MAX_BYTES):
    if max_bytes == EXPANDED_TEST_ROUND_BYTES:
        # The expanded TEST genesis cannot activate the pinned storage adapter.
        return read_json(root / f"{height:08d}.json", max_bytes=max_bytes), False
    if max_bytes != MAX_BYTES:
        raise LedgerError("unsupported certified history envelope")
    return versioned_seals.read(root, height)


def verify_certified(ledger, seal, *, witness_keys=()):
    """Replay proposal-bound phase proofs and an independent native certificate."""
    _object(seal, label="unified peer seal")
    standard = isinstance(ledger, StandardNativeLedger)
    if "evolution_registry" in ledger._state:
        from cryptogenesis.evolution_transitions import CONSENSUS_V2, uses
        from . import direct_round

        if uses(ledger._state, "consensus", CONSENSUS_V2):
            advanced = direct_round.verify(ledger, seal)
            if witness_keys:
                from cryptogenesis.history import _observes_history
                _observes_history(witness_keys)(advanced, seal["native_block"])
            return advanced
    sustained = standard and ledger.genesis.get("round_protocol") == SUSTAINED_ROUND_PROFILE
    expected = SUSTAINED_SEAL_FORMAT if sustained else GOVERNED_SEAL_FORMAT
    if seal.get("format") == SUSTAINED_SEAL_FORMAT and not sustained:
        raise LedgerError("compact round seals require the sustained round genesis profile")
    prepared = seal.get("format") == expected
    if standard and not prepared:
        raise LedgerError("standard native finality requires an authenticated live intent")
    candidates = seal.get("candidates")
    if prepared:
        if type(candidates) is not list or len(candidates) != 1:
            raise LedgerError("governed live finality requires the sole certified candidate")
        live_intents(ledger, candidates[0], standard=standard, governed=True, certified_readback=True)
    routes = Routes(ledger, candidates, prepared_timeouts=prepared)
    observations = seal.get("lock_observations")
    if type(observations) is not list or len(observations) not in (0, 2):
        raise LedgerError("invalid unified lock observations")
    if prepared and observations:
        raise LedgerError("governed live finality does not use fixture lock observations")
    if observations:
        if len(routes.proposals) != 2 or seal["precommits"]["round"] < 2:
            raise LedgerError("competing locks require a later certified round")
        roster = tuple(sorted(routes.state["validators"]))
        for number, observation in enumerate(observations):
            _object(observation, {"vote", "prevotes"}, "unified competing lock")
            vote, prevotes = observation["vote"], observation["prevotes"]
            check_packet(routes, vote)
            routes.verify(prevotes)
            candidate = routes.proposals[number]
            if ((vote["kind"], vote["round"], vote["proposal"], vote["validator"])
                    != ("precommit", number, candidate, leader(roster, number, routes.anchor["height"]))
                    or (prevotes["phase"], prevotes["round"], prevotes["proposal"])
                    != ("prevote", number, candidate)):
                raise LedgerError("competing lock does not bind to its candidate and proof")
    base = {key: value for key, value in seal.items() if key not in ("candidates", "lock_observations")}
    if prepared:
        base["format"] = SEAL_FORMAT
    advanced = verify_seal(ledger, base, rules=routes)
    if witness_keys:
        from cryptogenesis.history import _observes_history
        _observes_history(witness_keys)(advanced, seal["native_block"])
    return advanced


class CachedCrypto(RestoredCrypto):
    @lru_cache(maxsize=2048)
    def verify(self, algorithm, public, signature, message):
        return super().verify(algorithm, public, signature, message)


class StandardCrypto(OpenSSLCrypto):
    def sign(self, key, message):
        if isinstance(key, DeviceKey):
            return key.sign(self, message)
        return super().sign(key, message)

    @lru_cache(maxsize=256)
    def verify(self, algorithm, public, signature, message):
        return super().verify(algorithm, public, signature, message)


def _bridge_spec(bridge):
    return (bridge._sandbox.toolchain_bindings, bridge.identity, bridge._program,
            (bridge._public_size, bridge._secret_size), bridge._signature_size, bridge._name)


@contextmanager
def _node_crypto(path, specs):
    if not specs:
        yield StandardCrypto()
        return
    from cryptogenesis.sovereign_pq import Sandbox, export_network_filter
    from .detached_bridge import DetachedSignatureBridge

    with ExitStack() as stack:
        bridges = []
        for bindings, identity, program, key_sizes, signature_size, name in specs:
            workspace = Path(stack.enter_context(TemporaryDirectory(prefix="bridge-", dir=path))).resolve()
            policy = stack.enter_context(TemporaryFile(dir=path))
            export_network_filter(policy.fileno())
            sandbox = Sandbox(workspace, policy, toolchain_bindings=bindings)
            sandbox.probe()
            bridges.append(DetachedSignatureBridge(sandbox, identity, program=program, key_sizes=key_sizes,
                                                   signature_size=signature_size, name=name))
        yield CachedCrypto(*bridges)


def _wallet_path(node, version):
    return node / f"wallet-{version}.json"


def peer_packets(fetch, identity):
    value = fetch(identity, "/messages")
    return value if type(value) is list and len(value) <= 100 else []


class _Node:
    standard_store_type = StandardNativeStore

    def __init__(self, identity, root, genesis, crypto, server, endpoints, *, fetch=None, durable_floors=(),
                 external_signing=False, certified_base=None, checkpoint_witnesses=(), activation=None,
                 federation_history=None):
        self.identity = identity
        self.root = root
        self.node = root / identity
        self.crypto = crypto
        self.server = server
        self.endpoints = endpoints
        self.fetch = fetch if fetch is not None else lambda name, path: get_peer_value(endpoints[name], path)
        standard = genesis.get("round_protocol") in NATIVE_ROUND_PROFILES
        self.disk_history = genesis.get("round_protocol") == SUSTAINED_ROUND_PROFILE
        if external_signing and not standard:
            raise LedgerError("native device signing requires the standard-only round profile")
        if certified_base is not None and (not self.disk_history or not external_signing):
            raise LedgerError("validator checkpoint restart requires the sustained profile and device continuity")
        self.external_signing = external_signing
        self.certified_base = certified_base
        self.checkpoint_witnesses = checkpoint_witnesses
        self.ledger_type = StandardNativeLedger if standard else UnifiedLedger
        self.store_type = self.standard_store_type if standard else UnifiedStore
        self.ledger = self.ledger_type(genesis, crypto) if certified_base is None else certified_base.fork()
        self.store_options = {} if certified_base is None else {"certified_base": certified_base}
        if federation_history is not None:
            federation_history.bind(self.ledger)
            self.store_options["federation_history"] = federation_history
        if "financial_authority" in genesis and (
                not isinstance(activation, AuthorizedActivation) or activation.chain_id != self.ledger.chain_id
                or not external_signing):
            raise LedgerError("financial peer startup requires exact independent activation and device custody")
        if "compute_admission" in genesis and not activation.compute_review:
            raise LedgerError("financial Compute peer startup requires the separate reviewed program profile")
        if "commerce_admission" in genesis and not activation.commerce_review:
            raise LedgerError("financial commerce peer startup requires the separate reviewed application profile")
        self.base_height = self.ledger.height
        self.store_path = self.node / "native"
        self.seals = []
        self.sources = {}
        self.store = self._open_store(genesis, crypto)
        self.peer = self.db = None
        self.plan = None
        try:
            if durable_floors and self.store._pinned_validator != identity:
                raise LedgerError("roster restart requires the preexisting native signer identity")
            for height, tip in durable_floors:
                if (self.store.ledger.height < height or
                        block_id(self.store.block(height)["body"]) != tip):
                    raise LedgerError("existing native store does not reach the exact trusted roster checkpoint")
            persisted = self.store.ledger._state
            parked_signer = (genesis.get("validator_capacity") == COMMITTEE_TEST_PROFILE
                             and self.store._pinned_validator == identity)
            if (identity in genesis["validators"] or identity in persisted["validators"]
                    or identity in persisted["retired_validators"] or parked_signer):
                self._activate()
            directory = self.node / "seals"
            retained = self._retained_heights(directory)
            for height, position in enumerate(retained, start=self.ledger.height + 1):
                if position != height:
                    raise LedgerError("unified sealed history is not a contiguous prefix")
                record = self._read_recovery(directory, height)
                self._install(record["seal"], record["source"], durable=True)
            if self.store.ledger.height > self.ledger.height:
                raise LedgerError("persisted unified native state lacks its matching round certificates")
            self.initial_height = self.ledger.height
            self._report()
            if self.disk_history:
                self.server.read_seal = self.certified_frame
        except BaseException:
            self.store.close()
            raise

    def _open_store(self, genesis, crypto):
        return self.store_type(self.store_path, genesis, crypto=crypto, **self.store_options)

    def _wallet(self, policy, _retired):
        if self.ledger_type is StandardNativeLedger:
            if self.external_signing:
                return load_devices(self.node / f"signers-{policy['version']}.json", policy)
            keys = load_wallet(_wallet_path(self.node, policy["version"]), self.crypto)
            if {suite: key.public_key for suite, key in keys.items()} != policy["keys"]:
                raise LedgerError("standard validator wallet differs from the certified enrollment")
            return keys
        doc = _read_regular(_wallet_path(self.node, policy["version"]), private=True)
        _object(doc, label="unified private wallet")
        if doc.keys() != policy["keys"].keys():
            raise LedgerError("unified wallet does not match the certified role")
        keys = {}
        for suite, item in doc.items():
            _object(item, {"public", "private"}, "unified private key")
            if item["public"] != policy["keys"][suite]:
                raise LedgerError("unified wallet key differs from the certified enrollment")
            keys[suite] = KeyPair(suite, b64decode(item["private"], validate=True), item["public"])
        return keys

    def _activate(self):
        self.store.close()
        self.store = self.store_type(self.store_path, self.ledger.genesis, crypto=self.crypto,
                                     validator=self.identity, wallet_resolver=self._wallet, **self.store_options)

    def _compact_storage(self):
        from cryptogenesis.evolution_transitions import STORAGE_V2, uses
        return uses(self.ledger._state, "storage", STORAGE_V2)

    def _read_retained(self, height):
        return read_retained_seal(self.node / "seals", height, max_bytes=self.ledger.round_envelope_budget)[0]

    def _retained_heights(self, directory):
        retained = [int(entry.stem) for entry in directory.glob("*.json")]
        return sorted(retained + versioned_seals.heights(directory))

    def _read_recovery(self, directory, height):
        compact = self._compact_storage()
        budget = self.ledger.round_envelope_budget
        if not compact and budget == EXPANDED_TEST_ROUND_BYTES:
            # The expanded TEST profile admits JSON only. Do not let a duplicate
            # indexed height pass by taking the larger JSON read path.
            if height in versioned_seals.heights(directory):
                raise LedgerError("certified record conflicts with its storage era")
            return read_retained_seal(directory, height, max_bytes=budget)[0]
        return versioned_seals.read(directory, height, expected_compressed=compact)[0]

    def _persist_seal(self, height, record):
        if self._compact_storage():
            versioned_seals.write(self.node / "seals", height, record)
        else:
            write_json(self._seal_path(height), record, max_bytes=self.ledger.round_envelope_budget)

    def _seal_path(self, height):
        return self.node / "seals" / f"{height:08d}.json"

    def certified_frame(self, path):
        if not path.startswith("/certified/"):
            return None
        value = path.removeprefix("/certified/")
        if not value.isascii() or not value.isdecimal() or len(value) > 19:
            return None
        height = int(value)
        if not self.base_height < height <= self.ledger.height:
            return None
        try:
            return canonical(self._read_retained(height)["seal"], max_bytes=self.ledger.round_envelope_budget)
        except (ValueError, OSError, KeyError, TypeError, sqlite3.DatabaseError):
            return None

    @property
    def active(self):
        return self.identity in self.ledger._state["validators"]

    def _report(self):
        state = self.ledger._state
        report = {
            "height": self.ledger.height, "tip": self.ledger.tip, "pid": os.getpid(),
            "store_height": self.store.ledger.height, "initial_height": self.initial_height,
            "active": self.active, "epoch": state["epoch"],
            "retired_families": state["retired_families"], "sources": self.sources,
        }
        wire_pin = getattr(self.server, "wire_pin", None)
        if wire_pin is not None and wire_pin() is not None:
            report["framed_reads"] = self.server.framed_reads
        if self.disk_history:
            report["accounts"] = len(state["accounts"])
        else:
            report["balances"] = {name: entry["balance"] for name, entry in state["accounts"].items()}
        write_json(self.node / "status.json", report, replace=True)

    def _matches_installed_block(self, height, native, durable):
        return self.store.block(height) == native

    def _install(self, seal, source, *, durable=False, advanced=None):
        if source not in ("local-quorum", "peer-sync"):
            raise LedgerError("unknown unified certificate source")
        if advanced is None:
            advanced = verify_certified(self.ledger, seal, witness_keys=self.checkpoint_witnesses)
        height = advanced.height
        native = seal["native_block"]
        if not durable:
            record = {"source": source, "seal": seal}
            self._persist_seal(height, record)
            if self.plan and self.plan["scenario"] == {"interrupt": self.identity}:
                write_json(self.node / "interrupted.json", {
                    "height": height, "tip": advanced.tip, "store_height": self.store.ledger.height,
                    "prior_store_height": self.store.ledger.height, "pid": os.getpid(),
                }, replace=True)
                os._exit(INTERRUPTED)
        if not self.disk_history:
            self.seals.append(seal)
        if self.store.ledger.height < height:
            if self.store.validator is not None:
                self.store.commit(native)
            elif self.identity in advanced._state["validators"]:
                keys = self._wallet(advanced._state["validators"][self.identity], advanced._state["retired_families"])
                if self.disk_history:
                    blocks = (self._read_retained(position)["seal"]["native_block"]
                              for position in range(self.base_height + 1, height + 1))
                    self.store.install_member(self.identity, None, advanced.tip, keys, blocks=blocks)
                else:
                    with TemporaryDirectory(dir=self.node) as prefix:
                        path = Path(prefix) / "ledger.jsonl"
                        archive.write_archive(path, self.ledger.genesis, [seal["native_block"] for seal in self.seals],
                                              crypto=self.crypto, ledger_type=self.ledger_type)
                        self.store.install_member(self.identity, path, advanced.tip, keys)
                self._activate()
        if self.store.ledger.height >= height and not self._matches_installed_block(height, native, durable):
            raise LedgerError("unified durable seal and native store disagree")
        self.ledger = advanced
        self.sources[str(height)] = source
        if self.disk_history:
            self.sources.pop(str(height - 128), None)
        else:
            self.server.sealed[f"/certified/{height}"] = canonical(seal, max_bytes=self.ledger.round_envelope_budget)
        if not durable:
            self._report()

    def _install_local(self, peer, native):
        final = peer.finality
        number, candidate = final["round"], final["proposal"]
        votes = peer.proof("prevote", number, candidate)
        proposer = leader(peer.roster, number, peer.rules.anchor["height"])
        proposal = peer.inbox.get(("proposal", number, candidate, proposer))
        timeouts = [peer.quorum("timeout", earlier) for earlier in range(number)]
        if not votes or not proposal or not all(timeouts):
            return False
        earlier = None if proposal["prior"] < 0 else peer.proof("prevote", proposal["prior"], candidate)
        if proposal["prior"] >= 0 and earlier is None:
            return False
        self._install({
            "format": SEAL_FORMAT, "anchor": peer.rules.anchor, "proposal": proposal, "timeouts": timeouts,
            "prior_prevotes": earlier, "prevotes": votes, "precommits": final, "native_block": native,
            "candidates": list(peer.proposals.values()), "lock_observations": [],
        }, "local-quorum")
        return True

    def _begin(self, plan):
        self.store._check_signing_keys()
        self.store.outages = frozenset(plan["outages"])
        proposals = [self.ledger.prepare_block(transactions) for transactions in plan["transactions"]]
        routes = Routes(self.ledger, proposals, outages=plan["outages"])
        path = self.node / f"round-{self.ledger.height + 1}.sqlite3"
        if path.is_symlink():
            raise LedgerError("unified round journal cannot be a symbolic link")
        self.db = sqlite3.connect(path, isolation_level=None)
        path.chmod(0o600)
        self.peer = Peer(self.identity, self.store, self.db, routes, proposals, self.store.keys,
                         self.server, None, install=self._install_local, round_wait=ROUND_WAIT)

    def _close_round(self):
        if self.db is not None:
            self.db.close()
            self.db = None
        self.peer = None
        self.plan = None
        self.server.wire = b"[]"

    def _partition(self, height):
        scenario = self.plan["scenario"] if self.plan is not None else None
        if type(scenario) is dict and "partition" in scenario and not (self.root / f"healed-{height}").exists():
            for group in scenario["partition"]:
                if self.identity in group:
                    return group
            return [self.identity]
        return self.endpoints

    def _capture_locks(self, peer, height):
        for number in (0, 1):
            if self.identity != leader(peer.roster, number, height):
                continue
            vote = peer.own.get(("precommit", number))
            path = self.node / f"lock-{height}-{number}.json"
            if vote is not None and not path.exists():
                prevotes = peer.proof("prevote", number, vote["proposal"])
                if prevotes:
                    write_json(path, {"vote": vote, "prevotes": prevotes})

    def _split_delivers(self, peer, packet, height):
        if (self.plan["scenario"] == "split-lock" and peer.number < 2 and type(packet) is dict
                and packet.get("kind") == "prevote" and packet.get("round") in (0, 1)):
            return self.identity == leader(peer.roster, packet["round"], height)
        return True

    def poll(self):
        if self.identity in self.ledger._state["retired_validators"]:
            return
        height = self.ledger.height + 1
        plan_file = self.root / "plans" / f"{height}.json"
        if self.plan is None and plan_file.exists():
            self.plan = read_json(plan_file)
            if self.plan["parent"] != self.ledger.tip:
                raise LedgerError("unified placement differs from the certified parent")
        neighbors = self._partition(height)
        for name in neighbors:
            if name == self.identity:
                continue
            sealed = self.fetch(name, f"/certified/{height}")
            if sealed is None:
                continue
            try:
                advanced = verify_certified(self.ledger, sealed)
            except (ValueError, TypeError, KeyError):
                continue
            self._install(sealed, "peer-sync", advanced=advanced)
            self._close_round()
            return
        if self.plan is None or self.identity not in self.ledger._state["validators"]:
            return
        if self.peer is None:
            self._begin(self.plan)
        peer = self.peer
        for name in peer.roster:
            if name == self.identity or name not in neighbors:
                continue
            for packet in peer_packets(self.fetch, name):
                if self._split_delivers(peer, packet, height):
                    peer.receive(packet)
        peer.consensus()
        if self.plan["scenario"] == "split-lock":
            self._capture_locks(peer, height)
        peer.apply()
        if peer.completed:
            self._close_round()
        else:
            peer.publish()

    def close(self):
        self._close_round()
        self.store.close()


def _run(identity, reservation, endpoints, root, genesis, specs, ready, stopped, transport=None):
    with _node_crypto(root / identity, specs) as crypto:
        fetch = None
        if transport is None:
            server = _Server(reservation.getsockname(), _Handler, bind_and_activate=False)
            server.socket.close()
            server.socket = reservation
            server.server_activate()
        else:
            server = transport.server(reservation, _Handler)
            client = transport.client()
            fetch = lambda name, path: client.fetch(transport.endpoints[name], path)
        server.wire, server.sealed = b"[]", {}
        thread = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
        thread.start()
        peer = None
        try:
            peer = _Node(identity, root, genesis, crypto, server, endpoints, fetch=fetch)
            ready.value = 1
            while not stopped.value:
                peer.poll()
                time.sleep(0.04)
        finally:
            with suppress(OSError):
                server.shutdown()
                server.server_close()
            if peer is not None:
                peer.close()


class Network:
    """Supply fixture intents and faults while peers produce their own finality."""

    def __init__(self, root, ledger, wallets, *, use_tls=False):
        if ledger.height != 0:
            raise LedgerError("the unified fixture starts from its pinned genesis")
        self.root = Path(root).resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.genesis = ledger.genesis
        if isinstance(ledger, StandardNativeLedger):
            self.ledger = StandardNativeLedger(self.genesis, StandardCrypto())
            self.specs = ()
        else:
            crypto = CachedCrypto(ledger.crypto.bridge, ledger.crypto.replacement)
            self.ledger = UnifiedLedger(self.genesis, crypto)
            self.specs = tuple(_bridge_spec(bridge) for bridge in (crypto.bridge, crypto.replacement))
        self.plans, self.seals = {}, []
        self.context = multiprocessing.get_context("spawn")
        self.stopped = self.context.Value("b", 0, lock=False)
        self.members, self.sockets, self.endpoints = {}, {}, {}
        for identity, keys in wallets.items():
            self.stage_wallet(identity, 1, keys)
            reservation = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            reservation.bind(("127.0.0.1", 0))
            self.sockets[identity] = reservation
            self.endpoints[identity] = reservation.getsockname()[1]
        self.transport = lab_transport(self.root / "transport", self.endpoints) if use_tls else None
        self.client = self.transport.client(OBSERVER) if self.transport is not None else None

    def fetch(self, identity, path):
        if self.client is not None:
            return self.client.fetch(self.transport.endpoints[identity], path)
        return get_peer_value(self.endpoints[identity], path)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.stopped.value = 1
        for identity in list(self.members):
            self.stop(identity, graceful=True)
        for connection in self.sockets.values():
            connection.close()

    def stage_wallet(self, identity, version, keys):
        _identifier(identity, "unified validator")
        _integer(version, 1, label="wallet version")
        destination = _wallet_path(self.root / identity, version)
        if isinstance(self.ledger, StandardNativeLedger):
            save_wallet(destination, keys)
            return
        write_json(destination, {
            suite: {"public": key.public_key, "private": b64encode(key.private_pem).decode("ascii")}
            for suite, key in keys.items()
        })

    def _wait(self, predicate, reason):
        deadline = time.monotonic() + WORKER_TIMEOUT
        while time.monotonic() < deadline:
            for identity, process in self.members.items():
                if process.exitcode not in (None, INTERRUPTED):
                    raise LedgerError(f"peer {identity} exited at {reason} with status {process.exitcode}")
            value = predicate()
            if value:
                return value
            time.sleep(0.06)
        raise LedgerError(f"peers did not complete {reason} within the qualification budget")

    def start(self, identities):
        started = []
        for identity in identities:
            if identity in self.members:
                raise LedgerError(f"unified peer {identity} is already running")
            flag = self.context.Value("b", 0, lock=False)
            transport = self.transport.role(identity) if self.transport is not None else None
            role = self.context.Process(
                target=_run, name=identity,
                args=(identity, self.sockets[identity], self.endpoints, self.root, self.genesis,
                      self.specs, flag, self.stopped, transport),
            )
            role.start()
            self.members[identity] = role
            started.append(flag)
        self._wait(lambda: all(flag.value for flag in started), "unified peer startup")

    def stop(self, identity, *, graceful=False):
        process = self.members.pop(identity)
        pid = process.pid
        if graceful:
            process.join(timeout=2)
        if process.is_alive():
            process.kill()
        process.join(timeout=5)
        if process.is_alive():
            raise LedgerError("peer did not release its durable signing store")
        process.close()
        return pid

    def _read_status(self, identity):
        path = self.root / identity / "status.json"
        if identity in self.members and self.members[identity].exitcode is None and path.exists():
            result = read_json(path)
            if result["pid"] == self.members[identity].pid:
                return result

    def status(self, identity, height):
        def observed():
            value = self._read_status(identity)
            return value if value is not None and value["height"] >= height else None
        return self._wait(observed, f"peer {identity} applied height {height}")

    def wait_interruption(self, identity, height):
        def observed():
            path = self.root / identity / "interrupted.json"
            if path.exists() and self.members[identity].exitcode == INTERRUPTED:
                value = read_json(path)
                if value["height"] == height and value["pid"] == self.members[identity].pid:
                    return value
        return self._wait(observed, f"peer {identity} interrupted its durable install")

    def packets(self, identity):
        return peer_packets(self.fetch, identity)

    def publish(self, transactions, *, alternatives=(), outages=(), scenario=None):
        height = self.ledger.height + 1
        candidates = [transactions, *alternatives]
        proposals = [self.ledger.prepare_block(candidate) for candidate in candidates]
        Routes(self.ledger, proposals, outages=outages)
        if scenario == "split-lock" and len(proposals) != 2:
            raise LedgerError("split-lock delivery needs two valid candidates")
        if type(scenario) is dict:
            if "partition" in scenario:
                members = [member for group in scenario["partition"] for member in group]
                if len(members) != len(set(members)) or set(members) != self.ledger._state["validators"].keys():
                    raise LedgerError("partition must cover each active identity exactly once")
            elif set(scenario) != {"interrupt"} or scenario["interrupt"] not in self.ledger._state["validators"]:
                raise LedgerError("install interruption must select one active identity")
        elif scenario not in (None, "split-lock"):
            raise LedgerError("unknown unified fixture scenario")
        write_json(self.root / "plans" / f"{height}.json", {
            "parent": self.ledger.tip, "transactions": candidates, "outages": list(outages), "scenario": scenario,
        })
        self.plans[height] = {"scenario": scenario, "proposals": proposals}
        return height

    def heal(self, height):
        scenario = self.plans[height]["scenario"]
        if self.ledger.height != height - 1 or type(scenario) is not dict or "partition" not in scenario:
            raise LedgerError("healing requires the current planned partition")
        write_json(self.root / f"healed-{height}", {"height": height, "parent": self.ledger.tip})

    def observe_halt(self, height, expected):
        if height != self.ledger.height + 1:
            raise LedgerError("halt observation must use the next certified height")
        routes = Routes(self.ledger, self.plans[height]["proposals"])
        prior = self.ledger.tip
        started = time.monotonic()
        while time.monotonic() - started < ROUND_WAIT + 0.8:
            for identity in expected:
                node = self._read_status(identity)
                if (node is None or node["tip"] != prior or node["height"] != height - 1
                        or self.fetch(identity, f"/certified/{height}") is not None):
                    raise LedgerError("the declared halt did not preserve every observed parent")
            time.sleep(0.08)
        timeouts = []
        for identity in expected:
            for item in self.packets(identity):
                if item["kind"] == "timeout" and item["validator"] == identity and item["round"] == 0:
                    check_packet(routes, item)
                    timeouts.append(item)
        return {"height": height - 1, "tip": prior, "peers": {name: self._read_status(name) for name in expected},
                "timeouts": timeouts, "milliseconds": round((time.monotonic() - started) * 1000)}

    def finalize(self, height, *, expected):
        if height != self.ledger.height + 1 or not expected:
            raise LedgerError("finality must extend the exact current parent")
        statuses = {name: self.status(name, height) for name in expected}
        if not any(status["sources"].get(str(height)) == "local-quorum" for status in statuses.values()):
            raise LedgerError("the peer cohort did not record a locally assembled quorum")
        host = next(iter(expected))
        seal = self._wait(lambda: self.fetch(host, f"/certified/{height}"),
                          f"a public peer certificate at height {height}")
        if canonical(seal["candidates"]) != canonical(self.plans[height]["proposals"]):
            raise LedgerError("healed or certified candidates differ from the authorized fixture intents")
        if self.plans[height]["scenario"] == "split-lock":
            roster = tuple(sorted(self.ledger._state["validators"]))
            seal["lock_observations"] = [
                read_json(self.root / leader(roster, number, height) / f"lock-{height}-{number}.json")
                for number in (0, 1)
            ]
        advanced = verify_certified(self.ledger, seal)
        if any(status["height"] != height or status["store_height"] != height or status["tip"] != advanced.tip
               for status in statuses.values()):
            raise LedgerError("local native stores did not converge on the certified head")
        self.ledger = advanced
        self.seals.append(seal)
        return seal
