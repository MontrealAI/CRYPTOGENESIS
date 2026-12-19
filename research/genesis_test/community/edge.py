"""TLS-only wallet ingress. No peer protocol, wallet keys, static files or admin API."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import socketserver
import ssl
import struct
import threading
import time
from collections import deque

import h11

H11 = 'e577fb0742b14b529fbe10157e88e7bdacf59c9dfa8982e6082a20ff8202f2e8'
POST = frozenset(('/accounts', '/quote', '/fund', '/send'))
READ = re.compile(r'/(?:profile|anchor|head|availability|round/[1-9][0-9]{0,18}|proof/[0-9a-f]{64}|bodies/[1-9][0-9]{0,18}/[1-4]\?certified=1)')
MAX_IN, MAX_OUT = 131072, 2**21


def require(ok):
    if not ok:
        raise ValueError('refused')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def runtime():
    sources = sorted(Path(h11.__file__).parent.glob('*.py'))
    require(h11.__version__ == '0.16.0' and sha(b''.join(
        p.name.encode()+b'\0'+p.read_bytes() for p in sources)) == H11)


def uid(sock):
    return struct.unpack('3i', sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1]


def exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        part = sock.recv(n-len(buf))
        if not part:
            raise ValueError('incomplete frame')
        buf.extend(part)
    return bytes(buf)


def query(path, owner, route, body):
    # Only a single bounded, typed request over a private local socket.
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(10)
        conn.connect(os.fspath(path))
        return exchange(conn,owner,route,body)


def exchange(conn,owner,route,body):
    require(uid(conn) == owner)
    data = route.encode('ascii') + b'\n' + body
    conn.sendall(struct.pack('!I', len(data)) + data)
    status, size = struct.unpack('!HI', exact(conn, 6))
    require(status in (200, 400, 409, 429, 503) and 0 < size <= MAX_OUT)
    return status, exact(conn, size)


class Limits:
    def __init__(self):
        self.calls = deque()
        self.lock = threading.Lock()

    def take(self, ip, payout=False):
        with self.lock:
            now = time.monotonic()
            while self.calls and self.calls[0][0] <= now-60:
                self.calls.popleft()
            if len(self.calls) >= 480 or sum(1 for _, who, _ in self.calls if who == ip) >= 160:
                return False
            if payout and sum(1 for _, who, pay in self.calls if who == ip and pay) >= 8:
                return False
            self.calls.append((now, ip, payout))
            return True


def tls(certificate, private_key):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.set_alpn_protocols(['http/1.1'])
    ctx.load_cert_chain(certificate, private_key)
    return ctx


class Wallet(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        try:
            with self.server.context.wrap_socket(self.request, server_side=True) as sock:
                self.sock = sock
                self.http = h11.Connection(h11.SERVER, max_incomplete_event_size=8192)
                self.deadline = time.monotonic()+6
                try:
                    self.dispatch()
                except (ValueError, KeyError, TypeError, h11.RemoteProtocolError):
                    self.reply(400)
        except (OSError, ValueError, h11.ProtocolError):
            return

    def event(self):
        while True:
            event = self.http.next_event()
            if event is not h11.NEED_DATA:
                return event
            left = self.deadline-time.monotonic()
            if left <= 0:
                raise TimeoutError()
            self.sock.settimeout(left)
            data = self.sock.recv(8192)
            require(data)
            self.http.receive_data(data)

    def dispatch(self):
        req = self.event()
        require(isinstance(req, h11.Request) and req.http_version == b'1.1')
        method = req.method.decode('ascii')
        route = req.target.decode('ascii')
        hdr = dict(req.headers)
        require(len(route) <= 100 and len(hdr) == len(req.headers) and len(hdr) <= 48)
        require(hdr[b'host'].decode('ascii').lower() == self.server.host)
        require(not {b'transfer-encoding', b'content-encoding', b'upgrade', b'expect'} & hdr.keys())
        origin = hdr.get(b'origin')
        n = int(hdr.get(b'content-length', b'0'))
        if method == 'POST':
            require(hdr.get(b'content-type') == b'application/json' and 1 <= n <= MAX_IN)
        else:
            require(n == 0)
        body = bytearray()
        while True:
            event = self.event()
            if isinstance(event, h11.EndOfMessage):
                require(not event.headers and len(body) == n)
                break
            require(isinstance(event, h11.Data) and len(body)+len(event.data) <= n)
            body.extend(event.data)
        if (origin is not None or method != 'GET') and origin != self.server.origin:
            return self.reply(403)
        if method not in ('GET','POST','OPTIONS') or not (
                READ.fullmatch(route) if method == 'GET' else route in POST):
            return self.reply(404)
        if self.server.payments_only and route in ('/quote','/fund'):
            return self.reply(503)
        if not self.server.limits.take(self.client_address[0], method == 'POST' and route in ('/quote','/fund')):
            return self.reply(429)
        if method == 'OPTIONS':
            require(hdr.get(b'access-control-request-method') == b'POST' and
                    hdr.get(b'access-control-request-headers', b'').lower() == b'content-type')
            return self.reply(204, b'')
        try:
            status, data = query(self.server.worker, self.server.owner, route, bytes(body))
        except (OSError, ValueError):
            return self.reply(503)
        self.reply(status, data)

    def reply(self, status, data=b'{}'):
        headers = [(b'Content-Type', b'application/json'), (b'Content-Length', str(len(data)).encode()),
                   (b'Cache-Control', b'no-store'), (b'Connection', b'close'),
                   (b'Access-Control-Allow-Origin', self.server.origin), (b'Vary', b'Origin'),
                   (b'X-Content-Type-Options', b'nosniff'), (b'Referrer-Policy', b'no-referrer')]
        if status == 204:
            headers += [(b'Access-Control-Allow-Methods', b'POST'), (b'Access-Control-Allow-Headers', b'content-type')]
        self.sock.settimeout(5)
        frame = self.http.send(h11.Response(status_code=status, headers=headers))
        if data:
            frame += self.http.send(h11.Data(data=data))
        self.sock.sendall(frame + self.http.send(h11.EndOfMessage()))
        self.sock.settimeout(.3)
        try:
            self.sock.unwrap().close()
        except OSError:
            pass


class Ingress(socketserver.ThreadingMixIn, socketserver.TCPServer):
    request_queue_size = 32
    daemon_threads = False

    def __init__(self, listener, binding, context, worker, owner):
        runtime()
        socketserver.BaseServer.__init__(self, listener.getsockname(), Wallet)
        self.socket = listener
        self.payments_only = binding.get('payments_only',False)
        self.host = binding['gateway'].removeprefix('https://').lower()
        self.origin = binding['origin'].encode('ascii')
        self.worker, self.owner, self.context = worker, owner, context
        self.slots = threading.BoundedSemaphore(12)
        self.limits = Limits()

    def process_request(self, request, client_address):
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('binding','cert','key','worker'):
        p.add_argument('--'+name, required=True, type=Path)
    p.add_argument('--binding-sha256', required=True)
    p.add_argument('--worker-uid', required=True, type=int)
    args = p.parse_args()
    wire = args.binding.read_bytes()
    require(sha(wire) == args.binding_sha256)
    binding = json.loads(wire)
    require(binding['schema'] == 'community-test-2' and binding['edge'] == sha(Path(__file__).read_bytes()))
    require(os.getuid() != 0 and args.worker_uid not in (0, os.getuid()) and args.worker.is_absolute())
    require(int(os.environ['LISTEN_FDS']) == 1 and int(os.environ['LISTEN_PID']) == os.getpid())
    sock = socket.socket(fileno=3)
    require(sock.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN) == 1)
    with Ingress(sock, binding, tls(args.cert, args.key), args.worker, args.worker_uid) as srv:
        srv.serve_forever()
