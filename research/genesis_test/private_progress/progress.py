"""Private Community TEST 00001 progress bridge. No startup or authority path."""
from http.server import BaseHTTPRequestHandler
from threading import Lock
from ipaddress import IPv4Address, IPv4Network

from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import EXPANDED_TEST_ROUND_BYTES as LIMIT
from cryptogenesis.peer_tls import PeerClient, PeerTLSServer, read_topology

SEATS = frozenset(('seat-a', 'seat-b', 'seat-c', 'seat-d'))
FIELDS = {'anchor', 'timeout', 'announcement', 'prevote', 'prior', 'decision', 'messages'}
PATH = '/round-sync'
NETWORKS = tuple(map(IPv4Network, ('127.0.0.0/8', '10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')))


def checked(frame, anchor):
    if (type(frame) is not dict or set(frame) != FIELDS or
            type(frame['anchor']) is not dict or
            canonical(frame['anchor']) != canonical(anchor) or
            type(frame['messages']) is not list or len(frame['messages']) > 6):
        raise ValueError('not progress at the active anchor')
    return canonical(frame, max_bytes=LIMIT)


class Reader(BaseHTTPRequestHandler):
    """A single read of a cached public progress object. No calls to a signer."""
    def log_message(self, *args):
        pass

    def do_GET(self):
        data = self.server.cache.snapshot()
        if self.path != PATH or data is None:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class Progress:
    def __init__(self, seat, topology_file, topology_sha256, chain_id, ca, cert, key):
        topology = read_topology(topology_file, topology_sha256, chain_id)
        if set(topology.endpoints) != SEATS or topology.observer_pins:
            raise ValueError('only the four enrolled TEST seats')
        for peer in topology.endpoints.values():
            if not any(IPv4Address(peer.address) in network for network in NETWORKS):
                raise ValueError('private IPv4 endpoints only')
        self.credentials = topology.credentials_for(seat, ca, cert, key)
        self.endpoint = topology.endpoints[seat]
        self.peers = {k: v for k, v in topology.endpoints.items() if k != seat}
        self.client = PeerClient(self.credentials)
        self.lock = Lock()
        self.data = None
        self.chain_id = chain_id

    def server(self, reservation):
        if reservation.getsockname() != (self.endpoint.address, self.endpoint.port):
            raise ValueError('wrong local binding')
        server = PeerTLSServer(reservation, Reader, self.credentials,
                               [peer.pin for peer in self.peers.values()])
        server.cache = self
        return server

    def snapshot(self):
        with self.lock:
            return self.data

    def clear(self):
        with self.lock:
            self.data = None

    def publish(self, frame_text, anchor):
        # Take only the frame field of a local poll result. No stdio response proxy.
        if anchor['chain_id'] != self.chain_id:
            raise ValueError('chain')
        data = checked(loads(frame_text, max_bytes=LIMIT), anchor)
        with self.lock:
            self.data = data

    def poll(self, peer, anchor):
        if anchor['chain_id'] != self.chain_id:
            raise ValueError('chain')
        frame = self.client.fetch(self.peers[peer], PATH, round_budget=LIMIT)
        if frame is None:
            return None
        checked(frame, anchor)
        # The wire can never select a service command. Preserve outer codec limits.
        return canonical(['poll', frame], max_bytes=LIMIT + 128) + b'\n'
