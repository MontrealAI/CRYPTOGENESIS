"""Opt-in native TEST consensus using mutually authenticated proof reads."""

from concurrent.futures import ThreadPoolExecutor
from ctypes import CDLL, c_int, c_size_t
from functools import partial
from gc import collect
from hashlib import sha256
from itertools import batched
from pathlib import Path
import os
import socket
import sys
from time import monotonic, thread_time_ns

from cryptogenesis.codec import MAX_BYTES, canonical
from cryptogenesis.ledger import COMMITTEE_TEST_PROFILE, LedgerError
from cryptogenesis.peer_tls import PeerTLSServer
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet import write_json

from . import component_transport as transport
from . import proof_components as components
from .committee_test_transport import CommitteeTestTransport, permanently_exited
from .component_directory import PagedEndpoints
from .component_consensus import ComponentCrypto, ComponentNetwork, ComponentNode
from .live_admission_campaign import LiveNetwork
from .peer_tls_fixture import OBSERVER
from .sustained_peer import PROGRESS


DISCOVERY_PARALLELISM = 4
DISCOVERY_PER_POLL = 2 * DISCOVERY_PARALLELISM
PAGED_FALLBACK_INTERVAL = 1.0
ROUND_POLL = 0.04
IDLE_POLL = 0.64


def discovery_window(endpoints, cursor, limit=DISCOVERY_PER_POLL):
    """Visit every endpoint while keeping one poll's fan-out bounded."""
    if not endpoints:
        return (), cursor
    cursor %= len(endpoints)
    count = min(len(endpoints), limit)
    return tuple(endpoints[(cursor + index) % len(endpoints)] for index in range(count)), cursor + count


def release_parked_heap():
    collect()
    if sys.platform == "linux":
        trim = getattr(CDLL(None), "malloc_trim", None)
        if trim is not None:
            trim.argtypes, trim.restype = [c_size_t], c_int
            trim(0)


class RemoteComponentNode(ComponentNode):
    def __init__(self, identity, root, genesis, crypto, server, endpoints, *, coalesced_poll=False,
                 adaptive_poll=False, idle_poll=0.16, inventory_poll=False, batch_pages=False,
                 bounded_follower_sync=False, shared_certified_pool=None, shared_page_cache=None,
                 public_proof_reservation=None, **options):
        if not isinstance(server, PeerTLSServer) or "financial_authority" in genesis:
            raise LedgerError("remote proof peers require pinned TLS and a valueless TEST chain")
        if not ROUND_POLL <= idle_poll <= 1.0:
            raise LedgerError("remote TEST idle discovery interval must be 40 to 1000 ms")
        self.inbound = None
        self.progress_wire = None
        self.discovery_offsets = {}
        self.next_paged_fallback = 0.0
        self.previous_intake_peers = ()
        self.initial_discovery_offset = int.from_bytes(sha256(identity.encode("ascii")).digest()[:4], "big")
        self.coalesced_poll = coalesced_poll
        self.inventory_poll = inventory_poll
        self.batch_pages = batch_pages
        self.bounded_follower_sync = bounded_follower_sync
        self.shared_certified_pool = shared_certified_pool
        self.lab_root = None
        self.lab_fallback = 0.
        self.lab_candidate = None
        if os.getenv("SOV_DISPOSABLE_OPERATOR_LAB") == "shared":
            if (genesis.get("validator_capacity") != COMMITTEE_TEST_PROFILE
                    or not shared_certified_pool or not public_proof_reservation or not bounded_follower_sync):
                raise LedgerError("operator lab requires an isolated instrumented committee TEST")
            self.lab_root = Path(shared_certified_pool).parent / "operator-public-sync"
        self.public_proof_reservation = public_proof_reservation
        self.inventory_views = {}
        self.adaptive_poll = adaptive_poll
        self.idle_poll = idle_poll
        self.advanced_in_poll = False
        self.certificate_neighbors = (endpoints if isinstance(endpoints, PagedEndpoints)
                                      else tuple(name for name in sorted(endpoints) if name != identity))
        self.seal_persist_cpu_ns = 0
        self.poll_cpu_ns = {"idle_probe": 0, "round_or_certificate": 0}
        self.poll_views = {}
        self.committee_transport = (CommitteeTestTransport(endpoints, server.allowed_clients)
                                    if genesis.get("validator_capacity") == COMMITTEE_TEST_PROFILE else None)
        super().__init__(identity, root, genesis, crypto, server, endpoints,
                         committee_transport=self.committee_transport, **options)
        try:
            self.public_progress = transport.PageCache(self.node / "public-progress")
            self.download_cache = transport.PageCache(self.node / "proof-downloads")
            self.shared_page_cache = (None if shared_page_cache is None else transport.SharedPageCache(shared_page_cache))
            server.component_read = self._serve_component
            server.component_poll = self.coalesced_poll
            server.component_inventory = self.inventory_poll
            if self.committee_transport is not None:
                server.allowed_clients = self.committee_transport.allowed_at(self.ledger)
        except BaseException:
            self.close()
            raise

    def _certified_pool(self):
        return self.shared_certified_pool or self.node / "public-component-pool"

    def _publish_progress(self, frame, anchor):
        if frame == self._previous_progress:
            return
        prepared = components.prepare(frame, "progress", anchor)
        for identity, body in prepared.pages.items():
            self.public_progress.store(identity, body)
        self.progress_wire = canonical(prepared.manifest)
        self._previous_progress = frame

    def publish_queue(self):
        self.server.sealed["/transfer-intake"] = self.queue.broadcast()

    def _serve_component(self, path, page, seal):
        if path == transport.PROGRESS_PATH:
            return self.progress_wire
        if seal is not None:
            height = int(seal[1])
            if not self.base_height < height <= self.ledger.height:
                return None
            raw = read_bounded(self.node / "seals" / f"{height:08d}" / "manifest.json", MAX_BYTES + 1)
            return raw[:-1] if raw.endswith(b"\n") else None
        if page is not None:
            for folder in (self._certified_pool(), self.public_progress.root):
                try:
                    return components.read_page(folder, page[1], components.PAGE_BYTES)
                except FileNotFoundError:
                    continue
            return None
        return self.server.sealed.get(path)

    def enable_framed(self, server, client, endpoints):
        if self.wire_enrolled:
            raise LedgerError("remote TEST proof transport has no admitted wire-evolution registry")
        self.inbound = transport.ComponentPull(client, self.download_cache, batch_pages=self.batch_pages,
                                               seal_cache=self.shared_page_cache)
        self.remote_endpoints = endpoints

    def _install(self, seal, source, *, durable=False, advanced=None):
        previous = self.ledger._state["validators"].keys()
        if self.committee_transport is not None:
            for item in seal["native_block"]["body"]["transactions"]:
                self.committee_transport.check_intent(self.ledger, item)
        super()._install(seal, source, durable=durable, advanced=advanced)
        if self.lab_root and not durable and seal is self.lab_candidate:
            try:
                (self.lab_root / f"accepted-{self.ledger.height}-{self.identity}").touch()
            except OSError:
                pass  # Volatile instrumentation never controls durable progress.
        if self.committee_transport is not None:
            current = self.ledger._state["validators"].keys()
            if current != previous:
                self.previous_intake_peers = tuple(sorted(previous - current))
            self.server.allowed_clients = self.committee_transport.allowed_at(self.ledger)

    def _after_install(self):
        self.progress_wire = None
        super()._after_install()
        if self.shared_page_cache is not None and self.committee_transport is not None and not self.active:
            # A parked peer advertises the new certified seal. Its previous
            # round's progress pages are disposable and its journals are not.
            self.public_progress.clear()
            self.download_cache.clear()
            self.store.keys = None
            self.store.signing_policy_version = None
            stored, certified = self.store.ledger, self.ledger
            if (type(stored) is type(certified) and stored.chain_id == certified.chain_id
                    and stored.height == certified.height and stored.tip == certified.tip):
                # Installation already verified both copies against the same
                # native block. The next Store.commit forks before mutation.
                # The private database, vote locks and process lock stay open.
                self.store.ledger = certified

    def _report(self):
        super()._report()
        if self.inbound is not None:
            write_json(self.node / "proof-metrics.json", self.inbound.metrics, replace=True)
            write_json(self.node / "runtime-cpu.json", {
                "verification_calls": self.crypto.verification_calls,
                "verification_cache_hits": self.crypto.verification_cache_hits,
                "verification_backend_cpu_ns": self.crypto.verification_backend_cpu_ns,
                "seal_persist_cpu_ns": self.seal_persist_cpu_ns,
                "poll_thread_idle_probe_cpu_ns": self.poll_cpu_ns["idle_probe"],
                "poll_thread_round_or_certificate_cpu_ns": self.poll_cpu_ns["round_or_certificate"],
                "shared_certified_page_reads": 0 if self.shared_page_cache is None else self.shared_page_cache.shared_hits,
            }, replace=True)

    def _persist_seal(self, height, record):
        started = thread_time_ns()
        try:
            super()._persist_seal(height, record)
            if self.lab_root:
                # The link names immutable public bytes already charged to the reservation.
                try:
                    os.link(self.node / "seals" / f"{height:08}" / "manifest.json",
                            self.lab_root / f"manifest-{height}")
                except OSError:
                    pass  # Already offered, shared service lost or cache unavailable.
        finally:
            self.seal_persist_cpu_ns += thread_time_ns() - started

    def _certificate_neighbors(self):
        return self.certificate_neighbors

    def _discovery_roles(self, identities, route):
        follower = (getattr(self, "bounded_follower_sync", False) and route == "/certified"
                    and isinstance(identities, PagedEndpoints) and not self.active)
        # A standby samples one current signer and fills its remaining window
        # from replicas. Assigned voters keep their original discovery cadence.
        limit = 3 if follower else DISCOVERY_PER_POLL
        preferred = ()
        if route == "/certified" and self.committee_transport is not None:
            # The parent committee has the strongest chance of holding the next
            # seal. Keep part of each window for replicas outside that committee.
            roster = tuple(name for name in sorted(self.ledger._state["validators"])
                           if name != self.identity and name in self.remote_endpoints)
            key = "/certified/committee"
            preferred, position = discovery_window(
                roster, self.discovery_offsets.get(key, self.initial_discovery_offset), 1 if follower else DISCOVERY_PARALLELISM)
            self.discovery_offsets[key] = position
            limit -= len(preferred)
        if route == "/transfer-intake" and getattr(self, "previous_intake_peers", ()):
            # A signed pending payment may still be queued at a departing
            # operator. Only intake uses the previous roster, never voting.
            previous = tuple(name for name in self.previous_intake_peers if name != self.identity)
            key = "/transfer-intake/previous-committee"
            preferred, position = discovery_window(previous, self.discovery_offsets.get(key, 0), DISCOVERY_PARALLELISM)
            self.discovery_offsets[key] = position
            limit -= len(preferred)
        cursor = self.discovery_offsets.get(route, self.initial_discovery_offset)
        if isinstance(identities, PagedEndpoints):
            # Keep consulting the certified committee on every poll. The
            # wider directory gets its own cadence even during active rounds.
            now = monotonic()
            if preferred and now < self.next_paged_fallback:
                return preferred
            self.next_paged_fallback = now + PAGED_FALLBACK_INTERVAL
            names, position = identities.window(cursor, limit)
            peers = tuple(name for name in names if name != self.identity)
        else:
            peers, position = discovery_window(identities, cursor, limit)
        self.discovery_offsets[route] = position
        return tuple(dict.fromkeys((*preferred, *peers)))

    def poll(self):
        # Only reuse views within one pass. Certificate installation and voting
        # still use the existing native verifier and durable journals.
        height = self.ledger.height
        was_active = self.active
        round_open = self.peer is not None
        started = thread_time_ns()
        try:
            if permanently_exited(self.ledger, self.identity):
                self._admit_local()
            else:
                super().poll()
        finally:
            self.poll_views.clear()
            self.inventory_views.clear()
            self.advanced_in_poll = self.ledger.height != height
            if (self.advanced_in_poll and was_active and not self.active
                    and self.committee_transport is not None and self.shared_page_cache is not None):
                # Release the previous certified state and the old read workers
                # only after the poll frame, proofs and request iterators unwind.
                self._scope_ledger = self._scope = None
                self.requests.shutdown(wait=True)
                self.requests = ThreadPoolExecutor(max_workers=DISCOVERY_PARALLELISM,
                                                   thread_name_prefix="live-peer-read")
                release_parked_heap()
            mode = "round_or_certificate" if round_open or self.peer is not None or self.advanced_in_poll else "idle_probe"
            self.poll_cpu_ns[mode] += thread_time_ns() - started

    def wait_interval(self):
        # Keep draining certified history and processing active rounds before backing off.
        if self.adaptive_poll and self.peer is None and not self.advanced_in_poll:
            if getattr(self, "bounded_follower_sync", False) and not self.active:
                if getattr(self, "lab_root", None) and self.lab_root.is_dir():
                    return ROUND_POLL
                return self.idle_poll + (self.initial_discovery_offset % 16) * ROUND_POLL
            return self.idle_poll
        return ROUND_POLL

    def _fetch_peers(self, identities, path):
        if self.inbound is None:
            raise LedgerError("remote component reads must be admitted over pinned TLS")
        scope = self._proof_scope()
        peer = self.peer
        reference = (scope["height"], peer.number if peer else None,
                     bool(peer and peer.finality), len(peer.proposals) if peer else 0)
        if reference != self._inbound_context:
            self.inbound.seen.clear()
            if self.inventory_poll:
                self.inbound.seen_inventory_content.clear()
            self._inbound_context = reference
        route = "/certified" if path.startswith("/certified/") else path
        if route == "/certified" and getattr(self, "lab_root", None) and not self.active:
            from .operator_sync_lab import cached
            # The original caller verifies every suggestion against its own
            # certified ledger. On rejection, resume this generator over mTLS.
            candidate = cached(self.lab_root, scope)
            if candidate is not None:
                self.lab_candidate = candidate
                try:
                    yield candidate
                finally:
                    self.lab_candidate = None
            elif self.lab_root.is_dir() and monotonic() < self.lab_fallback:
                return
            self.lab_fallback = monotonic() + PAGED_FALLBACK_INTERVAL
        window = self._discovery_roles(identities, route)
        visited = tuple(self.remote_endpoints[name] for name in window
                        if not permanently_exited(self.ledger, name))
        if path == "/transfer-intake":
            discover = self.inbound.intake
        else:
            kind = "progress" if path == PROGRESS else "seal"
            discover = partial(self.inbound.discovery, scope=scope, kind=kind)
        alternates = dict(zip(visited, visited[1:] + visited[:1])) if len(visited) > 1 else {}
        for group in batched(visited, DISCOVERY_PARALLELISM):
            seal_path, queue_path, progress_path = transport.poll_routes(scope["height"])
            route = queue_path if path == "/transfer-intake" else progress_path if path == PROGRESS else seal_path
            regular = group
            if self.inventory_poll:
                missing = [endpoint for endpoint in group if endpoint not in self.inventory_views]
                load = partial(self.inbound.inventory, height=scope["height"])
                for endpoint, view in zip(missing, self.requests.map(load, missing), strict=True):
                    self.inventory_views[endpoint] = view
                regular = tuple(endpoint for endpoint in group if self.inventory_views[endpoint] is None)
            # A follower needs only a certificate. Active peers can reuse a
            # single authenticated exchange for seals, intake and progress.
            if self.coalesced_poll and self.active:
                missing = [endpoint for endpoint in regular if endpoint not in self.poll_views]
                load_view = partial(self.inbound.poll_view, height=scope["height"])
                for endpoint, view in zip(missing, self.requests.map(load_view, missing), strict=True):
                    self.poll_views[endpoint] = view
                legacy = [endpoint for endpoint in regular if self.poll_views[endpoint] is None]
                fallback = dict(zip(legacy, self.requests.map(discover, legacy), strict=True))
                readings = (fallback[endpoint] if endpoint in fallback
                            else self.inbound.view_reading(endpoint, route, self.poll_views[endpoint])
                            for endpoint in regular)
            else:
                readings = self.requests.map(discover, regular)
            regular_readings = dict(zip(regular, readings, strict=True))
            # Discover up to four small manifests simultaneously. Reconstruct
            # and pass at most one complete native packet to the verifier.
            for endpoint in group:
                try:
                    announced = self.inventory_poll and endpoint not in regular_readings
                    reading = (self.inbound.read_announced(endpoint, route, self.inventory_views[endpoint].get(route))
                               if announced else regular_readings[endpoint])
                    if path == "/transfer-intake":
                        value = self.inbound.queue(endpoint, reading)
                    elif path == PROGRESS:
                        value = self.inbound.packet(endpoint, scope, "progress", reading=reading)
                    else:
                        alternate = alternates.get(endpoint)
                        record = self.inbound.packet(endpoint, scope, "seal", alternate=alternate, reading=reading)
                        value = None if record is None else record["seal"]
                except (OSError, ValueError, TypeError, KeyError):
                    continue
                if value is not None:
                    if announced and path in ("/transfer-intake", PROGRESS):
                        self.inbound.remember_announced(route, reading[1])
                    yield value


class RemoteComponentNetwork(ComponentNetwork):
    """Launch separate local TEST operators that only exchange proofs via TLS."""

    handler = transport.ComponentHandler

    def __init__(self, root, ledger, wallets, *, memory_library, coalesced_poll=False,
                 adaptive_poll=False, idle_poll=0.16, inventory_poll=False, batch_pages=False, **options):
        LiveNetwork.__init__(self, root, ledger, wallets, tls=True, **options)
        for reservation in self.sockets.values():
            reservation.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.peer_type = partial(RemoteComponentNode, memory_library=memory_library,
                                 coalesced_poll=coalesced_poll, adaptive_poll=adaptive_poll, idle_poll=idle_poll,
                                 inventory_poll=inventory_poll, batch_pages=batch_pages)
        self.ledger = type(ledger)(self.genesis, ComponentCrypto(memory_library))
        self.observer = transport.ComponentPull(self.transport.client(OBSERVER),
                                                transport.PageCache(Path(root) / "observer-downloads"),
                                                batch_pages=batch_pages)
        self.observer_incomplete_proofs = 0

    def stop(self, identity, *, graceful=False):
        pid = super().stop(identity, graceful=graceful)
        # The parent holds a duplicate of each inherited listener. Close that
        # listening socket too, so a stopped role cannot accept a TCP connection.
        listener = self.sockets[identity]
        address = listener.getsockname()
        listener.close()
        reservation = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            reservation.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            reservation.bind(address)
        except BaseException:
            reservation.close()
            raise
        self.sockets[identity] = reservation
        return pid

    def fetch(self, identity, path):
        if not path.startswith("/certified/"):
            raise LedgerError("unsupported remote component observer path")
        endpoint = self.transport.endpoints[identity]
        try:
            retained = self.observer.packet(endpoint, components.anchor(self.ledger), "seal")
        except transport.IncompleteProof:
            # Retry within the caller's collection deadline. Verified pages
            # remain cached and an incomplete seal never reaches consensus.
            self.observer_incomplete_proofs += 1
            return None
        return None if retained is None else retained["seal"]
