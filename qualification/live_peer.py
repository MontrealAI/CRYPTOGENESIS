"""Launch one independently configured valueless native peer."""

from argparse import ArgumentParser
from contextlib import ExitStack, contextmanager
from ipaddress import ip_address
import json
import os
from pathlib import Path
import signal
import socket
import stat
from threading import Event, Thread
from time import time
from types import SimpleNamespace

from cryptogenesis.founder_authority import operational_deployment
from cryptogenesis.genesis_ceremony import verify_native_consents
from cryptogenesis.financial_gate import AuthorizedActivation, verify_new_launch
from cryptogenesis.history import _check_no_role_overlap, _observes_history
from cryptogenesis.ledger import LedgerError, NATIVE_ROUND_PROFILES, _identifier, _object, block_id
from cryptogenesis.peer_tls import PeerClient, PeerTLSServer, read_topology
from cryptogenesis.transport_renewal import operator_topology
from cryptogenesis.wallet import read_json

from .distributed_peer import _Handler
from .faest_bridge import open_bridge as open_faest
from . import financial_continuity
from .live_admission import LiveNode, submit_file
from .roster_restart import read_restart
from .service_supervision import poll_operator
from .sqisign_bridge import open_bridge as open_sqisign
from .unified_network import CachedCrypto, StandardCrypto, verify_certified
from .unified_rules import StandardNativeLedger, UnifiedLedger


@contextmanager
def _listener(address, port):
    family = socket.AF_INET6 if address.version == 6 else socket.AF_INET
    with socket.socket(family) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((str(address), port))
        yield listener


class _OperatorPeer(LiveNode):
    """Replay independence and membership requirements before joining the network."""

    def __init__(self, identity, root, genesis, crypto, server, endpoints, *, approval_keys, restart,
                 continuity=None, **options):
        self._observe_transport_independence = _observes_history(approval_keys) if approval_keys else None
        activation = options.get("activation")
        decisions = activation.founding_decisions if isinstance(activation, AuthorizedActivation) else None
        if genesis.get("native_asset", {}).get("symbol") == "SOV" and decisions is None:
            raise LedgerError("canonical SOV startup requires the separate version-two founder decisions")
        if continuity is not None and (not isinstance(continuity, financial_continuity.Continuation)
                                       or continuity.identity != identity or continuity.authorization != activation):
            raise LedgerError("commissioning evidence differs from the current identity or founding approval")
        self.authorized_deployment = continuity.deployment_id if continuity is not None else None
        self.founding_deadline = decisions.valid_until if decisions is not None and continuity is None else None
        if self.founding_deadline is not None and options.get("certified_base") is not None:
            raise LedgerError("continuing SOV startup requires verified commissioning evidence")
        self.restart = restart
        self._transport_ready = False
        if restart is not None:
            restart.require_persisted_files(root / identity)
        super().__init__(identity, root, genesis, crypto, server, endpoints,
                         durable_floors=restart.floors if restart else (), **options)
        try:
            if continuity is not None:
                self._check_commissioned_store(continuity)
            if restart is not None:
                restart.check_roster(self.ledger, endpoints)
                if self.store.validator != identity:
                    raise LedgerError("roster restart requires a current durable validator")
                restart.persist(self.node)
            self._transport_ready = True
        except BaseException:
            self.close()
            raise

    def _check_commissioned_store(self, continuity):
        height = continuity.height
        if not self.base_height <= height <= self.ledger.height:
            raise LedgerError("the retained signer store does not cover the current commissioning checkpoint")
        if height == self.base_height:
            retained = self.certified_base.tip
        else:
            retained = block_id(self._read_retained(height)["seal"]["native_block"]["body"])
        if retained != continuity.block_id:
            raise LedgerError("the retained signer store conflicts with the current commissioning checkpoint")
        if not self._deployment_matches():
            raise LedgerError("the witnessed deployment differs from the retained signer store")
        if self.store.validator != self.identity or self.identity not in self.ledger.state["validators"]:
            raise LedgerError("continuing startup requires the current durable validator identity")

    def _deployment_matches(self):
        deployment = operational_deployment(self.ledger._state)
        return self.authorized_deployment == (deployment["id"] if deployment is not None else None)

    def poll(self):
        if not self._deployment_matches():
            self._admit_local()
            return
        if self.founding_deadline is not None:
            if self.ledger.height:
                # Keep the first public certificate available for the enrolled
                # witnesses. The next phase requires authenticated restart.
                return
            if int(time()) >= self.founding_deadline:
                raise LedgerError("the founding approval expired before certified commencement")
        super().poll()

    @property
    def active(self):
        return (self._deployment_matches() and (self.founding_deadline is None or self.ledger.height == 0)
                and super().active)

    def _install(self, seal, source, *, durable=False, advanced=None):
        if self.founding_deadline is not None and self.ledger.height:
            raise LedgerError("retaining history after the first SOV certificate requires verified commissioning evidence")
        if not durable and not self._deployment_matches():
            raise LedgerError("continuing after the deployment cutover requires verified successor startup")
        if advanced is None:
            advanced = verify_certified(self.ledger, seal, witness_keys=self.checkpoint_witnesses)
        if self._observe_transport_independence is not None:
            self._observe_transport_independence(advanced, seal["native_block"])
        if self.restart is not None and advanced.height == self.restart.floors[0][0]:
            self.restart.check_roster(advanced, self.endpoints)
        super()._install(seal, source, durable=durable, advanced=advanced)
        if self.restart is not None and self._transport_ready:
            # Retain the last certified transition. Joining the next roster
            # requires an independently pinned topology and restart floor.
            self.restart.check_roster(advanced, self.endpoints)


@contextmanager
def open_operator(identity, state, initial, possession, crypto, topology, credentials, listener, *,
                  authority=None, restart=None, governed=False, outages=(), external_signing=False,
                  certified_base=None, checkpoint_witnesses=(), activation=None, continuity=None):
    """Validate genesis and durable state, then expose the live peer over mTLS."""
    start = certified_base if certified_base is not None else initial
    if restart is None and not start.state["validators"].keys() <= topology.endpoints.keys():
        raise LedgerError("the pinned genesis peers differ from the operator topology")
    if isinstance(initial, StandardNativeLedger):
        verify_native_consents(initial, possession)
    else:
        initial.verify_genesis_possession(possession)
    if authority is not None:
        _check_no_role_overlap(initial.state, authority.keyset)
        if certified_base is not None:
            _check_no_role_overlap(certified_base.state, authority.keyset)
            if set(authority.keyset) & set(checkpoint_witnesses):
                raise LedgerError("transport authorities and checkpoint witnesses must be distinct")
    if restart is not None:
        restart.check_topology(topology)
    client = PeerClient(credentials)

    def fetch(name, path):
        return client.fetch(topology.endpoints[name], path, round_budget=initial.round_envelope_budget)

    with ExitStack() as stack:
        pending = SimpleNamespace(wire=b"[]", sealed={})
        peer = _OperatorPeer(identity, state, initial.genesis, crypto, pending, topology.endpoints,
                             fetch=fetch, approval_keys=authority.keyset if authority else None,
                             restart=restart, governed=governed, outages=outages, external_signing=external_signing,
                             certified_base=certified_base, checkpoint_witnesses=checkpoint_witnesses,
                             activation=activation, continuity=continuity)
        stack.callback(peer.close)
        if peer.authorized_deployment is not None and (
                topology.endpoints.keys() != peer.ledger._state["validators"].keys() or not topology.observer_pins):
            raise LedgerError("the operational successor requires the current roster and independent observer topology")
        reservation = stack.enter_context(listener)
        server = PeerTLSServer(reservation, _Handler, credentials, topology.allowed_clients())
        stack.callback(server.server_close)
        server.wire, server.sealed = pending.wire, pending.sealed
        if peer.disk_history:
            server.read_seal = peer.certified_frame
        peer.server = server
        peer.enable_framed(server, client, topology.endpoints)
        worker = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
        worker.start()
        try:
            yield peer
        finally:
            server.shutdown()
            worker.join(timeout=3)


def _commissioning_inputs(args, genesis):
    current = tuple(getattr(args, name, None) for name in (
        "commissioning_receipt", "commissioning_checkpoint", "commissioning_witness_policy", "commissioning_witness_pin",
    ))
    opening = tuple(getattr(args, name, None) for name in (
        "opening_witness_policy", "opening_witness_pin", "opening_checkpoint",
    ))
    history_path = getattr(args, "commissioning_history", None)
    requested = any(current) or any(opening) or history_path is not None
    if (requested or getattr(args, "founding_package", None) is not None) and "financial_authority" not in genesis:
        raise LedgerError("unexpected financial authority evidence for a valueless genesis")
    if requested and not all(current):
        raise LedgerError("continuing startup requires the commissioning receipt and current independent checkpoint")
    sov = genesis.get("native_asset", {}).get("symbol") == "SOV"
    if requested and (sov or any(opening)) and not all(opening):
        raise LedgerError("continuing SOV startup requires the independent opening checkpoint and witness policy pin")
    return current, opening, history_path


def run(args):
    identity = _identifier(args.identity, "operator peer identity")
    state = args.state.resolve(strict=True)
    role = state / identity
    info = role.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.geteuid():
        raise ValueError("operator role requires its own private directory")
    base = read_topology(args.topology, args.topology_sha256, args.chain_id)
    restart = read_restart(role, args.roster_restart, args.roster_restart_sha256, args.predecessor_topology,
                           chain_id=args.chain_id, topology_pin=args.topology_sha256, ca=args.ca, topology=base)
    topology, authority = operator_topology(
        base, role, chain_id=args.chain_id, topology_pin=args.topology_sha256, ca=args.ca,
        authority_file=args.transport_authority, authority_pin=args.transport_authority_sha256,
        expected_head=args.transport_head, at_unix=int(time()),
    )
    if restart is not None and authority is not None and restart.ca_pem != authority.ca_pem:
        raise LedgerError("transport renewal and roster restart must use the same pinned CA")
    credentials = topology.credentials_for(identity, args.ca, args.certificate, args.tls_key,
                                           ca_pem=restart.ca_pem if restart else authority.ca_pem if authority else None)
    address = ip_address(args.listen)
    if "%" in args.listen:
        raise ValueError("use a numeric bind address without a zone suffix")
    genesis = read_json(args.genesis)
    possession = read_json(args.genesis_possession)
    stopping = Event()

    def stop(_number, _frame):
        stopping.set()

    with ExitStack() as stack:
        if args.prague_workers is not None:
            from .prague_live_launcher import operator_launcher

            stack.enter_context(operator_launcher(args.prague_workers))
        if genesis.get("round_protocol") in NATIVE_ROUND_PROFILES:
            crypto = StandardCrypto()
            initial = StandardNativeLedger(genesis, crypto)
        else:
            if args.sqisign_archive is None or args.faest_archive is None:
                raise LedgerError("the research genesis requires both pinned reserve archives")
            sqisign = stack.enter_context(open_sqisign(args.sqisign_archive, cmake_root=args.cmake_root))
            faest = stack.enter_context(open_faest(args.faest_archive))
            crypto = CachedCrypto(sqisign, faest)
            initial = UnifiedLedger(genesis, crypto)
        if initial.chain_id != args.chain_id:
            raise LedgerError("the supplied genesis differs from the independently pinned chain")
        certified_base, checkpoint_keys = None, ()
        inputs = (args.state_snapshot, args.state_bundle, args.state_witness_policy, args.state_witness_pin)
        if any(inputs):
            if not all(inputs) or not args.external_signing or restart is not None:
                raise LedgerError("checkpoint bootstrap requires all independent pins and existing device continuity")
            from .checkpoint_sync import page_name, restore_ledger
            certified_base, checkpoint_keys = restore_ledger(
                genesis, args.chain_id, read_json(args.state_witness_policy), args.state_witness_pin,
                read_json(args.state_bundle), read_json(args.state_snapshot / "manifest.json"),
                lambda commitment: read_json(args.state_snapshot / "pages" / page_name(commitment)),
                at_unix=int(time()), minimum_height=args.minimum_checkpoint_height, backend=crypto,
            )
        activation = None
        founding_package = getattr(args, "founding_package", None)
        continuity = None
        commissioning, opening, commissioning_history = _commissioning_inputs(args, genesis)
        deployment_manifest = getattr(args, "deployment_manifest", None)
        deployment_wheel = getattr(args, "deployment_wheel", None)
        sov = genesis.get("native_asset", {}).get("symbol") == "SOV"
        if ((deployment_manifest is not None or deployment_wheel is not None)
                and not (deployment_manifest is not None and deployment_wheel is not None
                         and "financial_authority" in genesis and (sov or all(commissioning)))):
            raise LedgerError("the deployment manifest and validator wheel require an authorized financial startup")
        if args.compute_admission and "compute_admission" not in genesis:
            raise LedgerError("unexpected Compute admission dossier for this genesis")
        if args.commerce_admission and "commerce_admission" not in genesis:
            raise LedgerError("unexpected commerce admission dossier for this genesis")
        if "financial_authority" in genesis:
            if not (args.activation_policy and args.activation_approval and args.release_sha and args.external_signing):
                raise LedgerError("financial peer is held pending independent release authorization and external signing")
            protected = set(checkpoint_keys) | (set(authority.keyset) if authority else set())
            reviewed_compute = None
            reviewed_commerce = None
            now = int(time())
            activation_policy = read_json(args.activation_policy)
            approval = _object(read_json(args.activation_approval), label="financial approval")
            release, topology_pin = args.release_sha, args.topology_sha256
            if all(commissioning):
                receipt = read_json(commissioning[0])
                reviewed_at = financial_continuity.observation_time(receipt, now)
                candidate = initial
                # Historic founding is verified against the original signed
                # commitments. A witnessed deployment authorizes the runtime.
                founding = _object(approval.get("statement"), label="original founding approval")
                release, topology_pin = founding.get("release"), founding.get("topology_sha256")
            else:
                reviewed_at = now
                candidate = certified_base if certified_base is not None else initial
            if "compute_admission" in genesis:
                if args.compute_admission is None:
                    raise LedgerError("financial Compute requires the separate exact signed review dossier")
                from .compute_admission import verify as verify_compute
                reviewed_compute = verify_compute(candidate, read_json(args.compute_admission), release=release,
                                                  topology=topology_pin, at_unix=reviewed_at,
                                                  protected_keys=protected)
            if "commerce_admission" in genesis:
                if args.commerce_admission is None:
                    raise LedgerError("financial commerce requires its separate exact signed review dossier")
                from .commerce_admission import verify as verify_commerce
                reviewed_commerce = verify_commerce(
                    candidate, read_json(args.commerce_admission), release=release,
                    topology=topology_pin, at_unix=reviewed_at, core_review=reviewed_compute,
                    protected_keys=protected,
                )
            scope = {"release_sha": release, "topology_sha256": topology_pin, "at_unix": now,
                     "compute_review": reviewed_compute, "commerce_review": reviewed_commerce,
                     "founding_package": founding_package}
            if not all(commissioning):
                activation = verify_new_launch(candidate, activation_policy, approval, other_keys=protected,
                                               continuity_pin=getattr(args, "pre_genesis_continuity_pin", None), **scope)
                if sov:
                    financial_continuity.verify_founding_runtime(
                        activation, approval, identity, deployment_manifest, args, opening=True,
                        founding_package=founding_package,
                    )
            else:
                from .native_history import seal_reader

                history_path = commissioning_history if commissioning_history is not None else role / "seals"
                archived = seal_reader(history_path, sealed_store=commissioning_history is None)
                first_witness = (read_json(opening[0]), opening[1], read_json(opening[2])) if all(opening) else None
                continuity = financial_continuity.verify(
                    initial, identity, archived, receipt, activation_policy, approval,
                    checkpoint_bundle=read_json(commissioning[1]), witness_policy=read_json(commissioning[2]),
                    witness_pin=commissioning[3], minimum_height=args.minimum_checkpoint_height,
                    protected_keys=protected, transport_keys=authority.keyset if authority else (), **scope,
                    first_witness=first_witness, runtime_release=args.release_sha,
                    runtime_topology=args.topology_sha256, deployment_manifest=deployment_manifest,
                    deployment_launch=args if deployment_wheel is not None else None,
                )
                activation = continuity.authorization
        listener = _listener(address, topology.endpoints[identity].port)
        for number in (signal.SIGINT, signal.SIGTERM):
            stack.callback(signal.signal, number, signal.signal(number, stop))
        with open_operator(identity, state, initial, possession, crypto, topology, credentials, listener,
                           authority=authority, restart=restart, governed=args.governed_migration,
                           outages=args.disable_signing_suite, external_signing=args.external_signing,
                           certified_base=certified_base, checkpoint_witnesses=checkpoint_keys,
                           activation=activation, continuity=continuity) as peer:
            poll_operator(peer, stopping)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    launch = modes.add_parser("run", help="start one pinned peer")
    launch.add_argument("--identity", required=True)
    launch.add_argument("--state", required=True, type=Path)
    launch.add_argument("--listen", required=True, help="numeric local bind address")
    launch.add_argument("--chain-id", required=True, help="independently trusted genesis commitment")
    launch.add_argument("--topology-sha256", required=True, help="independently agreed topology digest")
    launch.add_argument("--transport-authority", type=Path, help="independently authorized transport renewal policy")
    launch.add_argument("--transport-authority-sha256", help="independently trusted renewal policy digest")
    launch.add_argument("--transport-head", help="independently retained accepted transport revision digest")
    launch.add_argument("--roster-restart", type=Path, help="approved active-only transport and checkpoint manifest")
    launch.add_argument("--roster-restart-sha256", help="independently retained exact restart manifest digest")
    launch.add_argument("--predecessor-topology", type=Path, help="transport topology pinned by the restart manifest")
    launch.add_argument("--governed-migration", action="store_true",
                        help="admit preauthorized migration intents on the pinned valueless chain")
    launch.add_argument("--disable-signing-suite", action="append", default=[],
                        help="locally disable a research signing suite for a valueless rehearsal")
    launch.add_argument("--external-signing", action="store_true",
                        help="require native signing through enrolled local device brokers")
    launch.add_argument("--prague-workers", type=int, metavar="1–8",
                        help="opt in to supervised Prague V5 workers with bounded stock fallback")
    launch.add_argument("--state-snapshot", type=Path)
    launch.add_argument("--state-bundle", type=Path)
    launch.add_argument("--state-witness-policy", type=Path)
    launch.add_argument("--state-witness-pin")
    launch.add_argument("--minimum-checkpoint-height", type=int, default=1)
    launch.add_argument("--activation-policy", type=Path)
    launch.add_argument("--activation-approval", type=Path)
    launch.add_argument("--founding-package", type=Path, help="directory of exact signed founding artifacts")
    launch.add_argument("--pre-genesis-continuity-pin", help="independently retained current founding review commitment")
    launch.add_argument("--commissioning-receipt", type=Path, help="quorum receipt of the first certified SOV block")
    launch.add_argument("--commissioning-checkpoint", type=Path, help="fresh independently witnessed continuation checkpoint")
    launch.add_argument("--commissioning-witness-policy", type=Path)
    launch.add_argument("--commissioning-witness-pin", help="independently retained continuation witness policy digest")
    launch.add_argument("--commissioning-history", type=Path, help="public seals from genesis to the current checkpoint")
    launch.add_argument("--opening-checkpoint", type=Path, help="historic independent witness bundle for the first SOV block")
    launch.add_argument("--opening-witness-policy", type=Path)
    launch.add_argument("--opening-witness-pin", help="independently retained opening witness policy digest")
    launch.add_argument("--compute-admission", type=Path, help="separate signed financial Compute review package")
    launch.add_argument("--commerce-admission", type=Path, help="separate signed financial Ω Assets review package")
    launch.add_argument("--release-sha")
    launch.add_argument("--deployment-manifest", type=Path, help="exact production manifest for this authorized startup")
    launch.add_argument("--deployment-wheel", type=Path, help="approved validator wheel installed for this service")
    launch.add_argument("--describe-deployment-runtime", action="store_true",
                        help="read the effective executable and service configuration without starting the peer")
    for key in ("topology", "ca", "certificate", "tls-key", "genesis", "genesis-possession"):
        launch.add_argument(f"--{key}", required=True, type=Path)
    launch.add_argument("--sqisign-archive", type=Path)
    launch.add_argument("--faest-archive", type=Path)
    launch.add_argument("--cmake-root", type=Path)
    local = modes.add_parser("submit", help="offer a signed envelope to the local operator mailbox")
    local.add_argument("--role-directory", required=True, type=Path)
    local.add_argument("--governed-migration", action="store_true", help="submit a preauthorized migration intent")
    local.add_argument("--standard", action="store_true", help="submit to a standard-only native peer")
    local.add_argument("--test-committee", action="store_true", help="submit to a pinned valueless committee peer")
    local.add_argument("envelope", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "submit":
            print(json.dumps(submit_file(args.role_directory, args.envelope,
                                         governed=args.governed_migration,
                                         standard=args.standard or args.test_committee,
                                         committee_test=args.test_committee), sort_keys=True))
        elif args.describe_deployment_runtime:
            from .deployment_runtime import describe

            print(json.dumps(describe(args, opening=args.commissioning_receipt is None), sort_keys=True))
        else:
            run(args)
    except (OSError, ValueError) as error:
        parser.exit(1, f"valueless operator peer: {error}\n")


if __name__ == "__main__":
    main()
