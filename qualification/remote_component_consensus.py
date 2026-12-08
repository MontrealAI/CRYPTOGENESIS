"""Opt-in native TEST consensus using mutually authenticated proof reads."""

from functools import partial
from pathlib import Path

from cryptogenesis.codec import MAX_BYTES, canonical
from cryptogenesis.ledger import LedgerError
from cryptogenesis.peer_tls import PeerTLSServer
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.wallet import write_json

from . import component_transport as transport
from . import proof_components as components
from .component_consensus import ComponentCrypto, ComponentNetwork, ComponentNode
from .live_admission_campaign import LiveNetwork
from .peer_tls_fixture import OBSERVER
from .sustained_peer import PROGRESS


class RemoteComponentNode(ComponentNode):
    def __init__(self, identity, root, genesis, crypto, server, endpoints, **options):
        if not isinstance(server, PeerTLSServer) or "financial_authority" in genesis:
            raise LedgerError("remote proof peers require pinned TLS and a valueless TEST chain")
        self.inbound = None
        self.progress_wire = None
        super().__init__(identity, root, genesis, crypto, server, endpoints, **options)
        try:
            self.public_progress = transport.PageCache(self.node / "public-progress")
            self.download_cache = transport.PageCache(self.node / "proof-downloads")
            server.component_read = self._serve_component
        except BaseException:
            self.close()
            raise

    def _certified_pool(self):
        return self.node / "public-component-pool"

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
            name = page[1] + ".bin"
            for folder in (self._certified_pool(), self.public_progress.root):
                try:
                    return read_bounded(folder / name, components.PAGE_BYTES)
                except FileNotFoundError:
                    continue
            return None
        return self.server.sealed.get(path)

    def enable_framed(self, server, client, endpoints):
        if self.wire_enrolled:
            raise LedgerError("remote TEST proof transport has no admitted wire-evolution registry")
        self.inbound = transport.ComponentPull(client, self.download_cache)
        self.remote_endpoints = endpoints

    def _after_install(self):
        self.progress_wire = None
        super()._after_install()

    def _report(self):
        super()._report()
        if self.inbound is not None:
            write_json(self.node / "proof-metrics.json", self.inbound.metrics, replace=True)

    def _fetch_peers(self, identities, path):
        if self.inbound is None:
            raise LedgerError("remote component reads must be admitted over pinned TLS")
        scope = components.anchor(self.ledger)
        peer = self.peer
        reference = (scope["height"], peer.number if peer else None,
                     bool(peer and peer.finality), len(peer.proposals) if peer else 0)
        if reference != self._inbound_context:
            self.inbound.seen.clear()
            self._inbound_context = reference
        endpoints = tuple(self.remote_endpoints[name] for name in identities)
        for index, endpoint in enumerate(endpoints):
            try:
                if path == "/transfer-intake":
                    value = self.inbound.queue(endpoint)
                elif path == PROGRESS:
                    value = self.inbound.packet(endpoint, scope, "progress")
                elif path.startswith("/certified/"):
                    alternate = endpoints[(index + 1) % len(endpoints)] if len(endpoints) > 1 else None
                    value = self.inbound.packet(endpoint, scope, "seal", alternate=alternate)
                    value = None if value is None else value["seal"]
                else:
                    raise LedgerError("unsupported remote component read")
            except (OSError, ValueError, TypeError, KeyError):
                continue
            if value is not None:
                yield value


class RemoteComponentNetwork(ComponentNetwork):
    """Launch separate local TEST operators that only exchange proofs via TLS."""

    handler = transport.ComponentHandler

    def __init__(self, root, ledger, wallets, *, memory_library, **options):
        LiveNetwork.__init__(self, root, ledger, wallets, tls=True, **options)
        self.peer_type = partial(RemoteComponentNode, memory_library=memory_library)
        self.ledger = type(ledger)(self.genesis, ComponentCrypto(memory_library))
        self.observer = transport.ComponentPull(self.transport.client(OBSERVER),
                                                transport.PageCache(Path(root) / "observer-downloads"))

    def fetch(self, identity, path):
        if not path.startswith("/certified/"):
            raise LedgerError("unsupported remote component observer path")
        endpoint = self.transport.endpoints[identity]
        retained = self.observer.packet(endpoint, components.anchor(self.ledger), "seal")
        return None if retained is None else retained["seal"]
