"""Run the existing native peer with bounded proof components on one TEST host."""

from collections import OrderedDict
from functools import partial
from hashlib import sha384
from os import getpid
from time import monotonic_ns, thread_time_ns

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import COMMITTEE_TEST_PROFILE, COMPONENT_TEST_PROFILE, LedgerError
from cryptogenesis.node import NodeError
from cryptogenesis.research_storage import read_bounded, sha256
from cryptogenesis.wallet import write_json

from . import proof_components as components, unified_network
from .live_admission import LiveNode
from .live_admission_campaign import LiveNetwork
from .sustained_peer import PROGRESS, SustainedPeer
from .unified_rules import StandardNativeStore


MAX_CERTIFIED_BYTES = 128 * 1024 * 1024
MAX_VERIFICATION_ENTRIES = 4096


class ComponentCrypto(OpenSSLCrypto):
    def __init__(self, memory_library):
        super().__init__(memory_library=str(memory_library))
        self._verified = OrderedDict()
        self.verification_calls = 0
        self.verification_cache_hits = 0
        self.verification_backend_cpu_ns = 0

    def verify(self, algorithm, public_key, signature, message):
        self.verification_calls += 1
        digest = sha384(b"CRYPTOGENESIS/component-verification-memo/v1\x00")
        for value in (algorithm, public_key, signature, message):
            raw = value.encode("utf-8") if type(value) is str else value
            digest.update(len(raw).to_bytes(8, "big"))
            digest.update(raw)
        key = digest.digest()
        if key not in self._verified:
            started = thread_time_ns()
            try:
                verified = super().verify(algorithm, public_key, signature, message)
            finally:
                self.verification_backend_cpu_ns += thread_time_ns() - started
            if not verified:
                return False
            self._verified[key] = True
            if len(self._verified) > MAX_VERIFICATION_ENTRIES:
                self._verified.popitem(last=False)
        else:
            self.verification_cache_hits += 1
        self._verified.move_to_end(key)
        return True


class ComponentRoundPeer(SustainedPeer):
    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        self.round_wait = 25.0

    def _decode_decision(self, db, anchor, record):
        def fetch(identity, _):
            row = db.execute("SELECT payload FROM decision_components WHERE identity=?", (identity,)).fetchone()
            return row[0] if row else None

        return components.reconstruct(record, fetch, "decision", anchor)

    def _encode_decision(self, decision):
        prepared = components.prepare(decision, "decision", self.rules.anchor)
        # This write is in the parent's decision/finality transaction.
        self.db.execute("CREATE TABLE IF NOT EXISTS decision_components (identity TEXT PRIMARY KEY, payload BLOB NOT NULL)")
        self.db.executemany("INSERT INTO decision_components VALUES (?, ?)", prepared.pages.items())
        return canonical(prepared.manifest)

    def _publish_frame(self, value):
        self.server.publish_progress(value, self.rules.anchor)


class ComponentBlockStore(StandardNativeStore):
    """Index public TEST blocks already retained as durable, locally verified round seals."""

    reference = "@sovereign-component-block/v1:"

    def __init__(self, *args, replay_index=None, **kwargs):
        self._replay_index = replay_index
        try:
            super().__init__(*args, **kwargs)
        finally:
            self._replay_index = None

    def _replay_stored_block(self, height, data):
        if self._replay_index is None:
            return super()._replay_stored_block(height, data)
        # Store.__init__ still owns the process lock, pre-height vote checks,
        # enrollment anchor and the height/id check after each native commit.
        self.ledger = self._replay_index(self.ledger, height, data)

    def indexed_match(self, height, native):
        # Called only during cold round replay, after the locked store has
        # already authenticated every indexed block and pre-height vote lock.
        # Compare the freshly verified seal to the index, without decoding
        # that same public seal again. Accept no mismatch or missing record.
        row = self.db.execute("SELECT data FROM blocks WHERE height=?", (height,)).fetchone()
        if not row:
            return False
        if row[0].startswith(self.reference):
            return row[0] == self.reference + sha256(canonical(native))
        return self._decode_stored_block(height, row[0]) == native

    def bind_existing(self, identity, resolver):
        # Same process lock, DB, checked genesis, membership anchor, vote locks
        # and replayed ledger. Never bind an incoming or different signer.
        if (self.validator is not None or self._pinned_validator != identity
                or not self.ledger.committee_test or not self.ledger.height
                or self.keys is not None or self._lock is None):
            raise NodeError("requires the existing locked TEST identity")
        if identity not in self.ledger.genesis["validators"] and not self.db.execute(
                "SELECT 1 FROM metadata WHERE key='membership_bootstrap'").fetchone():
            raise NodeError("returning TEST role lacks its verified membership anchor")
        self.validator, self.wallet_resolver = identity, resolver
        if identity in self.ledger._state["validators"] and not self._retired():
            self._check_signing_keys()

    def _retained_native(self, height):
        folder = self.directory.parent / "seals" / f"{height:08d}"
        try:
            raw = read_bounded(folder / "manifest.json", MAX_BYTES + 1)
            scope = loads(raw)["anchor"]
            if scope["height"] != height or scope["chain_id"] != self.ledger.chain_id:
                raise NodeError("stored TEST block reference has a different certified position")
            return components.load(folder, "seal", scope)["seal"]["native_block"]
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise NodeError("cannot read the durable certified TEST block reference") from error

    def _encode_stored_block(self, block):
        raw = canonical(block)
        if canonical(self._retained_native(block["body"]["height"])) != raw:
            raise NodeError("native TEST block does not match its durably retained seal")
        return self.reference + sha256(raw)

    def _decode_stored_block(self, height, data):
        if not data.startswith(self.reference):
            return super()._decode_stored_block(height, data)
        block = self._retained_native(height)
        if self.reference + sha256(canonical(block)) != data:
            raise NodeError("durable TEST block reference differs from the certified archive")
        return block

    def _matches_stored_block(self, height, data, block):
        if not data.startswith(self.reference):
            return super()._matches_stored_block(height, data, block)
        return canonical(self._decode_stored_block(height, data)) == canonical(block)


class ComponentNode(LiveNode):
    sustained_peer_type = ComponentRoundPeer
    stream_progress = True

    def __init__(self, identity, root, genesis, crypto, server, endpoints, *, memory_library, **options):
        if genesis.get("validator_capacity") not in (COMPONENT_TEST_PROFILE, COMMITTEE_TEST_PROFILE):
            raise LedgerError("component peers require the authorized TEST component profile")
        self._replay_start = monotonic_ns()
        self.restart_cost = {"proof_load_ns": 0, "proof_count": 0, "round_install_ns": 0,
                             "verification_ns": 0, "indexed_verified": 0, "store_reused": False, "wallet_calls": 0,
                             "local_read_source": "durable seals"}
        self._previous_progress = None
        self._previous_intake = None
        self._seen = {}
        self._inbound_context = None
        self._scope_ledger = None
        self._scope = None
        self._retained_seal_bytes = None
        if genesis.get("validator_capacity") == COMMITTEE_TEST_PROFILE and getattr(self, "shared_certified_pool", None):
            self.standard_store_type = ComponentBlockStore
        server.publish_progress = self._publish_progress
        super().__init__(identity, root, genesis, ComponentCrypto(memory_library), server, endpoints, **options)

    def _open_store(self, genesis, crypto):
        # Only the initial compact, genesis-based TEST store can combine the
        # two passes. Live joins, checkpoint stores and rebinds are unchanged.
        if (self.store_type is not ComponentBlockStore or self.base_height or not self.disk_history
                or not hasattr(self, "_before_committee_block")):
            return super()._open_store(genesis, crypto)
        store = ComponentBlockStore(self.store_path, genesis, crypto=crypto, replay_index=self._replay_index,
                                    **self.store_options)
        # The peer must never share mutable state with later store commits.
        if store.ledger.height:
            try:
                self.ledger = store.ledger.fork()
            except BaseException:
                store.close()
                raise
        return store

    def _replay_index(self, parent, height, data):
        if parent.height + 1 != height or self.ledger.tip != parent.tip:
            raise LedgerError("retained TEST seal has the wrong parent")
        record = self._read_recovery(self.node / "seals", height)
        start = monotonic_ns()
        seal, source = record["seal"], record["source"]
        native = seal["native_block"]
        if source not in ("local-quorum", "peer-sync"):
            raise LedgerError("unknown unified certificate source")
        if data.startswith(ComponentBlockStore.reference):
            if data != ComponentBlockStore.reference + sha256(canonical(native)):
                raise NodeError("durable TEST block reference differs from the certified archive")
        elif canonical(loads(data)) != canonical(native):
            raise NodeError("stored native block differs from its certified seal")
        previous = self._before_committee_block(seal)
        # verify_certified validates round proofs and commits the native block
        # on a fork of this exact pre-height state. No cached tip is trusted.
        t = monotonic_ns()
        self.ledger = unified_network.verify_certified(parent, seal, witness_keys=self.checkpoint_witnesses)
        self.restart_cost["verification_ns"] += monotonic_ns() - t
        self._after_committee_block(previous)
        self.sources[str(height)] = source
        self.sources.pop(str(height - 128), None)
        self.restart_cost["round_install_ns"] += monotonic_ns() - start
        self.restart_cost["indexed_verified"] = height
        if height % 32 == 0:
            write_json(self.node / "startup-progress.json",
                       dict(self.restart_cost, pid=getpid(), elapsed_ns=monotonic_ns()-self._replay_start), replace=True)
        return self.ledger

    def _wallet(self, policy, retired):
        self.restart_cost["wallet_calls"] += 1
        return super()._wallet(policy, retired)

    def _activate(self):
        if (isinstance(self.store, ComponentBlockStore) and not hasattr(self, "initial_height")
                and self.store._pinned_validator == self.identity
                and self.store.ledger.height):
            start = monotonic_ns()
            self.store.bind_existing(self.identity, self._wallet)
            self.restart_cost["bind_ns"] = monotonic_ns() - start
            self.store.outages = self.outages
            self.restart_cost["store_reused"] = True
            return
        super()._activate()

    def _matches_installed_block(self, height, native, durable):
        if durable and isinstance(self.store, ComponentBlockStore):
            return self.store.indexed_match(height, native)
        return super()._matches_installed_block(height, native, durable)

    def _install(self, seal, source, *, durable=False, advanced=None):
        if not durable:
            return super()._install(seal, source, durable=durable, advanced=advanced)
        start = monotonic_ns()
        super()._install(seal, source, durable=True, advanced=advanced)
        self.restart_cost["round_install_ns"] += monotonic_ns() - start

    def _report(self):
        super()._report()
        if self.restart_cost.get("tip_visible_ns") is None and hasattr(self, "initial_height"):
            self.restart_cost["tip_visible_ns"] = monotonic_ns() - self._replay_start
            if self.restart_cost["store_reused"] and not self.active:
                start = monotonic_ns()
                write_json(self.node / "parked-startup.json",
                           dict(self.restart_cost, height=self.ledger.height, tip=self.ledger.tip, pid=getpid(),
                                active=self.active, signing_keys_loaded=self.store.keys is not None), replace=True)
                written = monotonic_ns() - start
                write_json(self.node / "parked-published.json",
                           dict(pid=getpid(), receipt_write_ns=written), replace=True)

    def _publish_progress(self, frame, anchor):
        if frame == self._previous_progress:
            return
        directory = self.node / "component-progress"
        prepared = components.prepare(frame, "progress", anchor)
        components.publish(directory, prepared, replace=True)
        # Publish the new inventory first. Readers racing the old inventory retry.
        for path in (directory / "parts").glob("*.bin"):
            if path.stem not in prepared.pages:
                path.unlink()
        self._previous_progress = frame

    def publish_queue(self):
        wire = self.queue.broadcast()
        if wire != self._previous_intake:
            write_json(self.node / "component-intake.json", loads(wire), replace=True)
            self._previous_intake = wire

    def _after_install(self):
        (self.node / "component-progress" / "manifest.json").unlink(missing_ok=True)
        self._previous_progress = None
        self._seen.clear()
        self._inbound_context = None
        super()._after_install()

    def _retained_heights(self, directory):
        start = monotonic_ns()
        heights = sorted(int(path.name) for path in directory.iterdir()
                         if path.name.isdecimal() and (path / "manifest.json").is_file()) if directory.exists() else []
        count = self.restart_cost["indexed_verified"]
        if count and heights[:count] != list(range(1, count + 1)):
            raise LedgerError("indexed TEST history lacks contiguous durable seals")
        # Report non-overlapping costs even though verification is inside open.
        overhead = start - self._replay_start - self.restart_cost["proof_load_ns"] - self.restart_cost["round_install_ns"]
        self.restart_cost.update(native_open_ns=overhead, discovery_ns=monotonic_ns()-start,
                                 open_inclusive_ns=start-self._replay_start,
                                 discovered_height=heights[-1] if heights else 0)
        return heights[count:]

    def _read_recovery(self, directory, height):
        start = monotonic_ns()
        result = components.load(directory / f"{height:08}", "seal", components.anchor(self.ledger))
        self.restart_cost["proof_load_ns"] += monotonic_ns() - start
        self.restart_cost["proof_count"] += 1
        return result

    def _read_retained(self, height):
        path = self.node / "seals" / f"{height:08}"
        # Serving retained history does not authenticate it as a new state transition.
        raw = read_bounded(path / "manifest.json", MAX_BYTES)
        scope = loads(raw)["anchor"]
        if scope["chain_id"] != self.ledger.chain_id or scope["height"] != height:
            raise LedgerError("retained native seal is filed under the wrong position")
        return components.load(path, "seal", scope)

    def _persist_seal(self, height, record):
        directory = self.node / "seals"
        target = directory / f"{height:08}"
        prepared = components.prepare(record, "seal", self._proof_scope())
        reservation = getattr(self, "public_proof_reservation", None)
        if reservation is not None:
            reservation.publish(target, prepared)
            return
        retry = target.exists()
        if self._retained_seal_bytes is None or retry:
            self._retained_seal_bytes = sum(path.stat().st_size for path in directory.rglob("*") if path.is_file())
        retained = self._retained_seal_bytes
        size = prepared.wire_bytes + 1  # Durable manifests have a newline delimiter.
        if retained + size > MAX_CERTIFIED_BYTES:
            raise LedgerError("certified TEST storage reservation exhausted")
        # A torn publish can leave parts behind. Recount on the next attempt.
        self._retained_seal_bytes = None
        components.publish(target, prepared, public_pool=self._certified_pool())
        if not retry:
            self._retained_seal_bytes = retained + size

    def _certified_pool(self):
        return self.root / "public-component-pool"

    def _proof_scope(self):
        if self._scope_ledger is not self.ledger:
            self._scope = components.anchor(self.ledger)
            self._scope_ledger = self.ledger
        return self._scope

    def _fetch_peers(self, identities, path):
        current = self.peer
        scope = self._proof_scope()
        context = (scope["height"], current.number if current else None,
                   bool(current and current.finality), len(current.proposals) if current else 0)
        if context != self._inbound_context:
            self._seen.clear()
            self._inbound_context = context

        def fetch():
            for name in identities:
                remote = self.root / name
                key = (name, path)
                try:
                    if path.startswith("/certified/"):
                        height = int(path.removeprefix("/certified/"))
                        yield components.load(remote / "seals" / f"{height:08}", "seal", scope)["seal"]
                        continue
                    directory = remote / "component-progress"
                    file = (directory / "manifest.json" if path == PROGRESS
                            else remote / "component-intake.json")
                    metadata = file.stat()
                    if metadata.st_size > MAX_BYTES:
                        continue
                    identity = metadata.st_ino, metadata.st_mtime_ns, metadata.st_size
                    if self._seen.get(key) == identity:
                        continue
                    value = (components.load(directory, "progress", scope) if path == PROGRESS
                             else loads(read_bounded(file, MAX_BYTES)))
                    self._seen[key] = identity
                    yield value
                except (OSError, ValueError, TypeError, KeyError):
                    continue
        return fetch()


class ComponentNetwork(LiveNetwork):
    """Run separate signers with a filesystem transport confined to a TEST host."""

    peer_type = ComponentNode

    def __init__(self, root, ledger, wallets, *, memory_library, **options):
        super().__init__(root, ledger, wallets, **options)
        self.peer_type = partial(ComponentNode, memory_library=memory_library)
        self.ledger = type(ledger)(self.genesis, ComponentCrypto(memory_library))

    def fetch(self, identity, path):
        if not path.startswith("/certified/"):
            raise LedgerError("unsupported component observer path")
        height = int(path.removeprefix("/certified/"))
        try:
            directory = self.root / identity / "seals" / f"{height:08}"
            return components.load(directory, "seal", components.anchor(self.ledger))["seal"]
        except FileNotFoundError:
            return None
