"""Start or observe an independently pinned, valueless proof-component operator."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from ipaddress import ip_address
from itertools import chain, pairwise
from pathlib import Path
import signal
from threading import Event, Thread
from time import time
import os
import stat
import sys

from cryptogenesis import history, native_federation as federation
from cryptogenesis.codec import canonical
from cryptogenesis.genesis_ceremony import verify_native_consents
from cryptogenesis.ledger import COMMITTEE_TEST_PROFILE, COMPONENT_TEST_PROFILE, LedgerError, _identifier
from cryptogenesis.node import Store
from cryptogenesis.peer_tls import Credentials, PeerClient, PeerTLSServer, certificate_pin
from cryptogenesis.research_storage import read_bounded, sha256
from cryptogenesis.wallet import read_json, write_json
from cryptogenesis.wallet_storage import private_lock

from . import proof_components as components
from .committee_test_transport import permanently_exited
from .component_directory import PagedEndpoints
from .component_topology import read_component_topology
from .component_transport import ComponentHandler, ComponentPull, MANIFEST_TYPE, PageCache, tag_for
from .consensus_scale_ramp import checkpoint
from .live_peer import _listener
from .production_preparation import assemble_directory
from .remote_component_consensus import IDLE_POLL, RemoteComponentNode
from .shared_proof_reservation import SharedProofReservation
from .service_supervision import poll_operator
from .unified_network import verify_certified
from .component_consensus import ComponentCrypto
from .federation_history_feed import FederationHistoryFeed
from .unified_rules import StandardNativeLedger, StandardNativeStore


HEAD_PATH = "/guardian-head"


class ReconstructionUnavailable(LedgerError):
    """The enrolled providers could not supply the requested certified prefix."""


class ReconstructionConflict(LedgerError):
    """The verified prefix disagrees with a separately retained checkpoint."""


class ReconstructionDestination(LedgerError):
    """A recovery destination is already in use."""


class OperatorHandler(ComponentHandler):
    def do_GET(self):
        if self.path != HEAD_PATH:
            return super().do_GET()
        body = getattr(self.server, "guardian_head", None)
        if body is None:
            return self._reply(404)
        return self._reply(200, body, MANIFEST_TYPE, tag_for(body))


class ObservedComponentNode(RemoteComponentNode):
    def __init__(self, *args, federation_feed=None, **options):
        self.federation_feed = federation_feed
        super().__init__(*args, federation_history=None if federation_feed is None else federation_feed.history,
                         **options)

    def fence_retired_clients(self):
        if isinstance(self.endpoints, PagedEndpoints):
            # The committee transport already checks retirement per authenticated connection.
            return
        retired = self.ledger._state["retired_validators"]
        leaves = {pin for identity in retired if identity in self.endpoints
                  for pin in self.endpoints[identity].pins()}
        self.server.allowed_clients = self.server.allowed_clients.difference(leaves)

    def _after_install(self):
        self.fence_retired_clients()
        super()._after_install()

    def poll(self):
        if self.federation_feed is not None:
            self.federation_feed.refresh()
        super().poll()
        head = {
            "chain_id": self.ledger.chain_id, "role": self.identity, "height": self.ledger.height,
            "tip": self.ledger.tip, "voting": self.active, "observed_unix": int(time()),
        }
        if self.federation_feed is not None:
            head.update(federation_events=self.federation_feed.position, federation_hold=self.federation_feed.blocked)
        self.server.guardian_head = canonical(head)


def test_genesis(genesis, expected_chain):
    if (genesis.get("validator_capacity") not in (COMPONENT_TEST_PROFILE, COMMITTEE_TEST_PROFILE)
            or genesis.get("native_asset", {}).get("symbol") != "TEST"
            or "financial_authority" in genesis or "evolution_registry" in genesis):
        raise LedgerError("the component operator requires the isolated valueless TEST profile")
    initial = StandardNativeLedger(genesis)
    if initial.chain_id != expected_chain:
        raise LedgerError("the component operator genesis differs from its independent chain pin")
    return initial


def operator_inputs(args, initial, topology):
    identity = _identifier(args.identity, "component operator identity")
    role = args.state.resolve(strict=True) / identity
    info = role.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.geteuid():
        raise LedgerError("component operator requires a private local state directory")
    possession = read_json(args.genesis_possession)
    verify_native_consents(initial, possession)
    ports = {name: topology.endpoints[name].port for name in initial.state["validators"]
             if name in topology.endpoints}
    if possession["ports"] != ports:
        raise LedgerError("component peers differ from the genesis-bound consent ports")
    ca_pem = None
    if getattr(args, "ca_sha256", None) is not None:
        raw = read_bounded(args.ca, 1024 * 1024)
        if sha256(raw) != args.ca_sha256:
            raise LedgerError("the service CA differs from its independently retained pin")
        ca_pem = raw.decode("ascii")
    credentials = topology.credentials_for(identity, args.ca, args.certificate, args.tls_key, ca_pem=ca_pem)
    library = args.libcrypto.resolve(strict=True)
    if sha256(read_bounded(library, 64 * 1024 * 1024)) != args.libcrypto_sha256:
        raise LedgerError("native component provider differs from its reviewed file pin")

    address = ip_address(args.listen)
    return identity, role, credentials, library, address


def load_federation_feed(args, initial):
    directory = getattr(args, "federation_feed", None)
    if federation.rotating(initial.genesis) != (directory is not None):
        raise LedgerError("the public history feed is required only for rotating native TEST federation")
    if directory is not None:
        feed = FederationHistoryFeed(directory, initial, receipt_budget=args.federation_receipt_budget)
        feed.catch_up()
        return feed
    return None


def operate(args, initial, topology, *, denial_cursor=None):
    paged = isinstance(topology.endpoints, PagedEndpoints)
    if paged and not initial.committee_test:
        raise LedgerError("paged contacts require the rotating committee TEST profile")
    identity, role, credentials, library, address = operator_inputs(args, initial, topology)
    if federation.rotating(initial.genesis):
        initial = StandardNativeLedger(initial.genesis, ComponentCrypto(library))
    feed = load_federation_feed(args, initial)
    listener = _listener(address, topology.endpoints[identity].port)
    stopping = Event()

    def stop(_signal, _frame):
        stopping.set()

    with ExitStack() as resources:
        reservation = resources.enter_context(listener)
        # Replace the initial single pin with the certified directory fence
        # before the listener thread starts accepting traffic.
        pins = topology.endpoints[identity].pins() if paged else topology.allowed_clients()
        server = PeerTLSServer(reservation, OperatorHandler, credentials, pins)
        resources.callback(server.server_close)
        server.wire, server.sealed = b"[]", {}
        shared_pool = getattr(args, "shared_public_proof_pool", None)
        shared_cache = getattr(args, "shared_public_page_cache", None)
        for path in {shared_pool, shared_cache} - {None}:
            metadata = path.lstat()
            if (not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.geteuid()
                    or metadata.st_mode & 0o077 or metadata.st_dev != role.stat().st_dev):
                raise LedgerError("shared public TEST proofs require a private local directory on the same device")
        if shared_cache is not None:
            if sys.platform != "linux":
                raise LedgerError("the shared public TEST page cache requires Linux")
            if shared_pool is not None and shared_cache.resolve() == shared_pool.resolve():
                raise LedgerError("refetchable proof cache must be separate from durable certified pages")
        capacity = getattr(args, "shared_public_proof_reservation", None)
        reservation = None
        if capacity is not None:
            if shared_pool is None or not initial.committee_test:
                raise LedgerError("a physical proof reservation requires the shared committee TEST archive")
            reservation = SharedProofReservation(shared_pool, capacity)
            resources.callback(reservation.close)
        if denial_cursor is not None and denial_cursor.matches_exit(identity, role, args.retirement_proof):
            # Only an already authenticated, keyless TEST worker can supply this
            # in-memory cursor. A cursor may refuse startup but never enable it.
            denial_cursor.hold(initial, identity, role, args.libcrypto_sha256, topology,
                               args.retirement_proof, shared_pool, reservation)
            raise LedgerError("a retirement-only TEST worker cannot enter service")
        peer = ObservedComponentNode(identity, role.parent, initial.genesis, None, server, topology.endpoints,
                                     memory_library=library, fetch=None, governed=True,
                                     coalesced_poll=True, adaptive_poll=True, idle_poll=IDLE_POLL,
                                     inventory_poll=getattr(args, "inventory_poll", False),
                                     batch_pages=getattr(args, "batch_pages", False),
                                     bounded_follower_sync=getattr(args, "bounded_follower_sync", False),
                                     shared_certified_pool=shared_pool, shared_page_cache=shared_cache,
                                     federation_feed=feed, public_proof_reservation=reservation)
        resources.callback(peer.close)
        retirement = getattr(args, "retirement_proof", None)
        if retirement is not None and not permanently_exited(peer.ledger, identity):
            if not initial.committee_test or peer.active:
                raise LedgerError("offline retirement proof requires a parked TEST committee identity")
            record = components.load(retirement, "seal", components.anchor(peer.ledger))
            seal = record["seal"]
            advanced = verify_certified(peer.ledger, seal)
            if not permanently_exited(advanced, identity):
                raise LedgerError("offline retirement proof does not retire this TEST committee identity")
            peer._install(seal, "peer-sync", advanced=advanced)
        peer.fence_retired_clients()
        if identity in peer.ledger._state["retired_validators"] or permanently_exited(peer.ledger, identity):
            raise LedgerError("the retained certified retirement holds this TEST operator")
        peer.enable_framed(server, PeerClient(credentials), topology.endpoints)
        for number in (signal.SIGINT, signal.SIGTERM):
            previous = signal.signal(number, stop)
            resources.callback(signal.signal, number, previous)
        worker = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": .05})
        worker.start()
        try:
            poll_operator(peer, stopping, wait_interval=peer.wait_interval)
        finally:
            server.shutdown()
            worker.join(timeout=3)


def _checkpoint_from_witness(anchor):
    return {"chain_id": anchor["chain_id"], "height": anchor["height"],
            "tip": anchor["block_id"], "state_root": anchor["state_root"]}


def _reconstruct_prefix(output, initial, topology, credentials, trusted, witness_keys, previous, relay_roles=(), feed=None):
    write_json(output / "genesis.json", initial.genesis)
    reader = ComponentPull(PeerClient(credentials), PageCache(output / "downloaded-pages"))
    used = set()
    parent = initial
    store = (Store(output / "native", initial.genesis) if feed is None
             else StandardNativeStore(output / "native", initial.genesis, federation_history=feed.history))
    with closing(store):
        for height in range(1, trusted["height"] + 1):
            scope = components.anchor(parent)
            preferred = {name: topology.endpoints[name] for name in parent._state["validators"]
                         if name in topology.endpoints}
            preferred.update((name, topology.endpoints[name]) for name in relay_roles)
            if isinstance(topology.endpoints, PagedEndpoints):
                offset = int(scope["parent"][:8], 16)
                names, _ = topology.endpoints.window(offset, 16)
                fallbacks = ((role, topology.endpoints[role]) for role in names if role not in preferred)
            else:
                fallbacks = ((name, endpoint) for name, endpoint in topology.endpoints.items()
                             if name not in preferred)
            providers = chain(preferred.items(), fallbacks)
            first = next(providers, None)
            if first is None:
                raise ReconstructionUnavailable("no pinned provider for the requested certified prefix")
            for (role, endpoint), (alternate_role, alternate) in pairwise(chain((first,), providers, (first,))):
                try:
                    record = reader.packet(endpoint, scope, "seal",
                                           alternate=alternate if alternate_role != role else None)
                    if record is None:
                        continue
                    seal = record["seal"]
                    advanced = verify_certified(parent, seal, witness_keys=witness_keys)
                except (OSError, ValueError, KeyError, TypeError):
                    continue
                prepared = components.prepare({"source": "peer-sync", "seal": seal}, "seal", scope)
                components.publish(output / "seals" / f"{height:08d}", prepared)
                store.commit(seal["native_block"])
                parent = advanced
                used.add(role)
                break
            else:
                raise ReconstructionUnavailable(
                    f"independent reconstruction lacks a valid native certificate at height {height}")
            if previous is not None and height == previous["height"] and checkpoint(parent) != previous:
                raise ReconstructionConflict("native history does not contain the independently retained earlier checkpoint")
        if checkpoint(store.ledger) != checkpoint(parent) or checkpoint(parent) != trusted:
            raise ReconstructionConflict("independent reconstruction differs from the trusted checkpoint")
    return reader.metrics, sorted(used)


def reconstruct(args, initial, topology):
    feed = load_federation_feed(args, initial)
    ca_pem = None
    ca_pin = getattr(args, "ca_sha256", None)
    if ca_pin is not None:
        raw = read_bounded(args.ca, 1024 * 1024)
        if sha256(raw) != ca_pin:
            raise LedgerError("the recovery CA differs from its independently retained pin")
        ca_pem = raw.decode("ascii")
    credentials = Credentials(args.ca, args.certificate, args.tls_key, ca_pem=ca_pem)
    if certificate_pin(args.certificate) not in topology.observer_pins:
        raise LedgerError("keyless reconstruction requires a separately pinned observer transport leaf")
    relay_roles = tuple(dict.fromkeys(getattr(args, "provider_role", ())))
    if len(relay_roles) > 32 or any(role not in topology.endpoints for role in relay_roles):
        raise LedgerError("keyless reconstruction requires bounded pinned provider roles")
    checkpoint_record = read_json(args.checkpoint)
    policy_path = getattr(args, "witness_policy", None)
    witness_pin = getattr(args, "witness_pin", None)
    previous_path = getattr(args, "previous_checkpoint", None)
    minimum = history._integer(getattr(args, "minimum_height", 1), 1, "retained checkpoint floor")
    if bool(policy_path) != bool(witness_pin) or previous_path is not None and policy_path is None:
        raise LedgerError("signed recovery requires an independent witness policy and pin")
    witness_keys, anchor, previous = (), None, None
    if policy_path is not None:
        policy = read_json(policy_path)
        prior = read_json(previous_path) if previous_path is not None else None
        anchor, witness_keys = history.authenticate(
            policy, witness_pin, checkpoint_record, minimum_height=minimum, previous=prior, at_unix=int(time()),
        )
        history.require_dual_family_witnesses(policy)
        history._observes_history(witness_keys)(initial, None)
        trusted = _checkpoint_from_witness(anchor)
        previous = _checkpoint_from_witness(prior) if prior is not None else None
    else:
        trusted = checkpoint_record
    if (type(trusted) is not dict or trusted.get("chain_id") != initial.chain_id
            or type(trusted.get("height")) is not int or trusted["height"] < minimum):
        raise LedgerError("keyless reconstruction requires a retained certified checkpoint for this chain and floor")
    result = {"checkpoint": trusted, "native_signer": False}
    with private_lock(args.output.parent / f".{args.output.name}.reconstruction.lock"):
        if args.output.exists() or args.output.is_symlink():
            raise ReconstructionDestination("keyless reconstruction needs a fresh output destination")
        with assemble_directory(args.output) as temporary:
            metrics, providers = _reconstruct_prefix(temporary, initial, topology, credentials, trusted, witness_keys,
                                                     previous, relay_roles, feed)
            result["transport"] = metrics
            if anchor is not None:
                history.validate_statement(checkpoint_record["statement"], policy, witness_pin, minimum_height=minimum,
                                           at_unix=int(time()))
                result.update(witness_anchor=anchor, previous_witness_anchor=prior, manifest_providers=providers)
            write_json(temporary / "reconstruction.json", result)
    return result


def main(*, denial_cursor=None):
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    operator, observer = (commands.add_parser(mode) for mode in ("run", "reconstruct"))
    for command in (operator, observer):
        command.add_argument("--genesis", type=Path, required=True)
        command.add_argument("--federation-feed", type=Path)
        command.add_argument("--federation-receipt-budget", type=int, default=1024)
        command.add_argument("--chain-id", required=True)
        command.add_argument("--topology", type=Path, required=True)
        command.add_argument("--topology-sha256", required=True)
        command.add_argument("--ca", type=Path, required=True)
        command.add_argument("--certificate", type=Path, required=True)
        command.add_argument("--tls-key", type=Path, required=True)
    operator.add_argument("--genesis-possession", type=Path, required=True)
    operator.add_argument("--identity", required=True)
    operator.add_argument("--state", type=Path, required=True)
    operator.add_argument("--listen", required=True)
    operator.add_argument("--libcrypto", type=Path, required=True)
    operator.add_argument("--libcrypto-sha256", required=True)
    operator.add_argument("--retirement-proof", type=Path)
    operator.add_argument("--inventory-poll", action="store_true",
                          help="enable experimental authenticated TEST inventory announcements")
    operator.add_argument("--batch-pages", action="store_true",
                          help="fetch missing authenticated TEST proof pages in bounded groups")
    operator.add_argument("--bounded-follower-sync", action="store_true",
                          help="stagger and bound certificate polling for standby TEST processes")
    operator.add_argument("--shared-public-proof-pool", type=Path,
                          help="reuse only verified public TEST component bytes from this local directory")
    operator.add_argument("--shared-public-page-cache", type=Path,
                          help="use a bounded local cache of refetchable public TEST proof pages")
    operator.add_argument("--shared-public-proof-reservation", type=int,
                          help="match the existing shared certified TEST archive capacity in bytes")
    observer.add_argument("--checkpoint", type=Path, required=True)
    observer.add_argument("--ca-sha256", help="independently retained recovery CA fingerprint")
    observer.add_argument("--witness-policy", type=Path, help="authenticate the checkpoint as a signed witness bundle")
    observer.add_argument("--witness-pin", help="independently retained policy commitment")
    observer.add_argument("--previous-checkpoint", type=Path, help="independently retained earlier witness anchor")
    observer.add_argument("--minimum-height", type=int, default=1)
    observer.add_argument("--provider-role", action="append", default=[],
                          help="prefer an independently pinned archive replica during recovery")
    observer.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    initial = test_genesis(read_json(args.genesis), args.chain_id)
    topology = read_component_topology(args.topology, args.topology_sha256, args.chain_id)
    if args.action == "run":
        operate(args, initial, topology, denial_cursor=denial_cursor)
    else:
        print(canonical(reconstruct(args, initial, topology)).decode("ascii"))


if __name__ == "__main__":
    main()
