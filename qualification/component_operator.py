"""Start or observe an independently pinned, valueless proof-component operator."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
from ipaddress import ip_address
from pathlib import Path
from tempfile import TemporaryDirectory
import signal
from threading import Event, Thread
from time import time
import os
import stat

from cryptogenesis.codec import canonical
from cryptogenesis.genesis_ceremony import verify_native_consents
from cryptogenesis.ledger import COMPONENT_TEST_PROFILE, LedgerError, _identifier
from cryptogenesis.node import Store
from cryptogenesis.peer_tls import Credentials, PeerClient, PeerTLSServer, certificate_pin
from cryptogenesis.research_storage import read_bounded, sha256
from cryptogenesis.wallet import read_json, write_json
from cryptogenesis.wallet_storage import sync_directory

from . import proof_components as components
from .component_topology import read_component_topology
from .component_transport import ComponentHandler, ComponentPull, MANIFEST_TYPE, PageCache, tag_for
from .consensus_scale_ramp import checkpoint
from .live_peer import _listener
from .remote_component_consensus import RemoteComponentNode
from .service_supervision import poll_operator
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger


HEAD_PATH = "/guardian-head"


class OperatorHandler(ComponentHandler):
    def do_GET(self):
        if self.path != HEAD_PATH:
            return super().do_GET()
        body = getattr(self.server, "guardian_head", None)
        if body is None:
            return self._reply(404)
        return self._reply(200, body, MANIFEST_TYPE, tag_for(body))


class ObservedComponentNode(RemoteComponentNode):
    def poll(self):
        super().poll()
        self.server.guardian_head = canonical({
            "chain_id": self.ledger.chain_id, "role": self.identity, "height": self.ledger.height,
            "tip": self.ledger.tip, "voting": self.active, "observed_unix": int(time()),
        })


def test_genesis(genesis, expected_chain):
    if (genesis.get("validator_capacity") != COMPONENT_TEST_PROFILE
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


def operate(args, initial, topology):
    identity, role, credentials, library, address = operator_inputs(args, initial, topology)
    listener = _listener(address, topology.endpoints[identity].port)
    stopping = Event()

    def stop(_signal, _frame):
        stopping.set()

    with ExitStack() as resources:
        reservation = resources.enter_context(listener)
        server = PeerTLSServer(reservation, OperatorHandler, credentials, topology.allowed_clients())
        resources.callback(server.server_close)
        server.wire, server.sealed = b"[]", {}
        peer = ObservedComponentNode(identity, role.parent, initial.genesis, None, server, topology.endpoints,
                                   memory_library=library, fetch=None, governed=True)
        resources.callback(peer.close)
        peer.enable_framed(server, PeerClient(credentials), topology.endpoints)
        for number in (signal.SIGINT, signal.SIGTERM):
            previous = signal.signal(number, stop)
            resources.callback(signal.signal, number, previous)
        worker = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": .05})
        worker.start()
        try:
            poll_operator(peer, stopping)
        finally:
            server.shutdown()
            worker.join(timeout=3)


def bootstrap_topology(paths, expected_sha256, chain_id):
    """Use any enrolled distribution copy that matches the independently retained pin."""
    if not 1 <= len(paths) <= 8:
        raise LedgerError("provide between one and eight enrolled topology copies")
    for path in paths:
        try:
            return read_component_topology(path, expected_sha256, chain_id)
        except (OSError, ValueError):
            continue
    raise LedgerError("no available topology copy matches the independent chain and SHA-256 pins")


def reconstruct(args, initial, topology, *, route_head=None):
    credentials = Credentials(args.ca, args.certificate, args.tls_key)
    if certificate_pin(args.certificate) not in topology.observer_pins:
        raise LedgerError("keyless reconstruction requires a separately pinned observer transport leaf")
    trusted = read_json(args.checkpoint)
    if (type(trusted) is not dict or trusted.keys() != {"chain_id", "height", "tip", "state_root"}
            or trusted["chain_id"] != initial.chain_id
            or type(trusted["height"]) is not int or trusted["height"] < 1):
        raise LedgerError("keyless reconstruction requires a retained certified checkpoint")
    if args.output.exists() or args.output.is_symlink():
        raise LedgerError("choose a new reconstruction destination")
    with TemporaryDirectory(dir=args.output.parent, prefix="native-bootstrap-") as temporary:
        stage = Path(temporary) / "verified"
        stage.mkdir(mode=0o700)
        result = reconstruct_into(initial, topology, trusted, credentials, stage, route_head=route_head)
        if args.output.exists() or args.output.is_symlink():
            raise LedgerError("reconstruction destination appeared while verifying the checkpoint")
        os.rename(stage, args.output)
        sync_directory(args.output.parent)
    print(canonical(result).decode("ascii"))
    return result


def reconstruct_into(initial, topology, trusted, credentials, output, *, route_head=None):
    write_json(output / "genesis.json", initial.genesis)
    reader = ComponentPull(PeerClient(credentials), PageCache(output / "downloaded-pages"))
    endpoints = tuple(topology.endpoints.items())
    sources = {}
    parent = initial
    with closing(Store(output / "native", initial.genesis)) as store:
        for height in range(1, trusted["height"] + 1):
            scope = components.anchor(parent)
            for index, (identity, endpoint) in enumerate(endpoints):
                try:
                    alternate = endpoints[(index + 1) % len(endpoints)][1] if len(endpoints) > 1 else None
                    record = reader.packet(endpoint, scope, "seal", alternate=alternate)
                    if record is None:
                        continue
                    seal = record["seal"]
                    advanced = verify_certified(parent, seal)
                except (OSError, ValueError, KeyError, TypeError):
                    continue
                prepared = components.prepare({"source": "peer-sync", "seal": seal}, "seal", scope)
                components.publish(output / "seals" / f"{height:08d}", prepared)
                store.commit(seal["native_block"])
                parent = advanced
                sources[identity] = sources.get(identity, 0) + 1
                break
            else:
                raise LedgerError(f"independent reconstruction lacks a valid native certificate at height {height}")
        if checkpoint(store.ledger) != checkpoint(parent) or checkpoint(parent) != trusted:
            raise LedgerError("independent reconstruction differs from the trusted checkpoint")
    result = {"checkpoint": trusted, "transport": reader.metrics, "certificate_sources": sources,
              "native_signer": False}
    if route_head is not None:
        result["operational_control_head"] = route_head
    write_json(output / "reconstruction.json", result)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    operator, observer = (commands.add_parser(mode) for mode in ("run", "reconstruct"))
    for command in (operator, observer):
        command.add_argument("--genesis", type=Path, required=True)
        command.add_argument("--chain-id", required=True)
        command.add_argument("--topology", type=Path, action="append", required=True,
                             help="repeat for alternate copies of the same pinned topology")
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
    observer.add_argument("--checkpoint", type=Path, required=True)
    observer.add_argument("--output", type=Path, required=True)
    observer.add_argument("--control-config", type=Path)
    observer.add_argument("--control-pin")
    history = observer.add_mutually_exclusive_group()
    history.add_argument("--control-journal", type=Path)
    history.add_argument("--control-store", type=Path)
    observer.add_argument("--control-floor")
    args = parser.parse_args()
    initial = test_genesis(read_json(args.genesis), args.chain_id)
    topology = bootstrap_topology(args.topology, args.topology_sha256, args.chain_id)
    if args.action == "run":
        operate(args, initial, topology)
        return
    anchors = (args.control_config, args.control_pin, args.control_journal or args.control_store, args.control_floor)
    if any(anchors):
        if not all(anchors):
            parser.error("provide the control configuration, history, and two independently retained pins together")
        from . import operational_store, operational_tasks
        from .operational_control import Control
        from .operational_sync import retained, validator_routes

        control = Control(read_json(args.control_config), args.control_pin)
        if control.task.config["checkpoint"]["chain_id"] != initial.chain_id:
            raise LedgerError("operational control belongs to a different native TEST chain")
        if args.control_store is not None:
            with closing(operational_tasks.database(args.control_store)) as db:
                view = operational_store.read(db, control, args.control_floor)
        else:
            _, view, _ = retained(control, args.control_journal, args.control_floor)
        now = int(time())
        if view.issued_at > now or not view.discoveries(now):
            raise LedgerError("operational discovery requires a current certified catalog")
        topology = validator_routes(control, view, topology, now)
        reconstruct(args, initial, topology, route_head=view.head)
    else:
        reconstruct(args, initial, topology)


if __name__ == "__main__":
    main()
