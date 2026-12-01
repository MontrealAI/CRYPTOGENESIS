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

from cryptogenesis.ledger import _identifier
from cryptogenesis.peer_tls import PeerClient, PeerTLSServer, read_topology
from cryptogenesis.wallet import read_json

from .distributed_peer import _Handler
from .faest_bridge import open_bridge as open_faest
from .live_admission import LiveNode, submit_file
from .sqisign_bridge import open_bridge as open_sqisign
from .unified_network import CachedCrypto
from .unified_rules import UnifiedLedger


@contextmanager
def _listener(address, port):
    family = socket.AF_INET6 if address.version == 6 else socket.AF_INET
    with socket.socket(family) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((str(address), port))
        yield listener


def run(args):
    identity = _identifier(args.identity, "operator peer identity")
    state = args.state.resolve(strict=True)
    role = state / identity
    info = role.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.geteuid():
        raise ValueError("operator role requires its own private directory")
    topology = read_topology(args.topology, args.topology_sha256, args.chain_id)
    credentials = topology.credentials_for(identity, args.ca, args.certificate, args.tls_key)
    address = ip_address(args.listen)
    if "%" in args.listen:
        raise ValueError("use a numeric bind address without a zone suffix")
    genesis = read_json(args.genesis)
    possession = read_json(args.genesis_possession)
    stopping = Event()

    def stop(_number, _frame):
        stopping.set()

    with ExitStack() as stack:
        sqisign = stack.enter_context(open_sqisign(args.sqisign_archive, cmake_root=args.cmake_root))
        faest = stack.enter_context(open_faest(args.faest_archive))
        crypto = CachedCrypto(sqisign, faest)
        initial = UnifiedLedger(genesis, crypto)
        if initial.chain_id != args.chain_id or not initial.state["validators"].keys() <= topology.endpoints.keys():
            raise ValueError("the pinned chain or its genesis peers differ from the operator topology")
        initial.verify_genesis_possession(possession)

        client = PeerClient(credentials)

        def fetch(name, path):
            return client.fetch(topology.endpoints[name], path)

        reservation = stack.enter_context(_listener(address, topology.endpoints[identity].port))
        server = PeerTLSServer(reservation, _Handler, credentials, topology.allowed_clients())
        stack.callback(server.server_close)
        server.wire, server.sealed = b"[]", {}
        peer = LiveNode(identity, state, genesis, crypto, server, topology.endpoints, fetch=fetch)
        stack.callback(peer.close)
        for number in (signal.SIGINT, signal.SIGTERM):
            stack.callback(signal.signal, number, signal.signal(number, stop))
        worker = Thread(target=server.serve_forever, daemon=True, kwargs={"poll_interval": 0.05})
        worker.start()
        try:
            while not stopping.wait(0.04):
                peer.poll()
        finally:
            server.shutdown()
            worker.join(timeout=3)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    launch = modes.add_parser("run", help="start one pinned peer")
    launch.add_argument("--identity", required=True)
    launch.add_argument("--state", required=True, type=Path)
    launch.add_argument("--listen", required=True, help="numeric local bind address")
    launch.add_argument("--chain-id", required=True, help="independently trusted genesis commitment")
    launch.add_argument("--topology-sha256", required=True, help="independently agreed topology digest")
    for key in ("topology", "ca", "certificate", "tls-key", "genesis", "genesis-possession",
                "sqisign-archive", "faest-archive"):
        launch.add_argument(f"--{key}", required=True, type=Path)
    launch.add_argument("--cmake-root", type=Path)
    local = modes.add_parser("submit", help="offer an owner-signed envelope to the local operator mailbox")
    local.add_argument("--role-directory", required=True, type=Path)
    local.add_argument("envelope", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "submit":
            print(json.dumps(submit_file(args.role_directory, args.envelope), sort_keys=True))
        else:
            run(args)
    except (OSError, ValueError) as error:
        parser.exit(1, f"valueless operator peer: {error}\n")


if __name__ == "__main__":
    main()
