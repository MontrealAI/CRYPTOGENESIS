"""Single-host TEST rehearsal. Never listens outside loopback. No live ledger."""
import argparse
import base64
import hashlib
import json
import lzma
import os
from pathlib import Path
import secrets
import socket
import socketserver
import subprocess
import sys
from contextlib import contextmanager
from threading import Thread
from time import perf_counter

HERE = Path(__file__).resolve().parent
SOURCE = (HERE.parents[1] / 'genesis_test/join/native/multiuser/live/continuous/'
          'commission/integrated/evidence/history.json.xz')
PIN = '2f5b15850bb46b122422a39411bb16823001f59f6a407d70a77aeb57436679ab'
CATALOG = '5cc29ec66eca4016dba9f027bb50505b027226a87fef968d88e42dffa83101b1'
TX = '6585849f8ef5a27764a94d09bb02a68ee16b5164d1ce6f75f4bd9fd3a2814f41'
RECEIPT = 'bafkreiayg4wdojqxgvqymdidzb3mb6gg3yoetun7asas5nu67gxy3zduue'
SIZE, BLOCK = 3400840, 262144
HOST = '127.0.0.1'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def cid(obj):
    data = json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()
    raw = bytes([1, 85, 18, 32]) + hashlib.sha256(data).digest()
    return 'b' + base64.b32encode(raw).decode().lower().rstrip('=')


def inspect(blob):
    """Check archive identity and reconstruct the receipt links. No signature claims."""
    require(len(blob) == SIZE and sha(blob) == PIN, 'Wrong archive')
    raw = lzma.decompress(blob)
    obj = json.loads(raw)
    profile = cid(obj['profile'])
    previous = None
    rows = obj['rows']
    require(len(rows) == obj['target']['height'] == 11, 'Unexpected history length')
    for height, row in enumerate(rows, 1):
        refs = {name: cid(value) for name, value in row.items()}
        if height == 1:
            first = cid(dict(schema='join-native-history-1', profile=profile,
                             **{k: [v] for k, v in refs.items()}))
            require(first == obj['pins']['cid'] == obj['target']['first'], 'Origin mismatch')
        if height == 7:
            require(refs['receipts'] == RECEIPT and row['receipts'][0]['packet']['id'] == TX,
                    'Receipt mismatch')
        previous = cid(dict(schema='node-native-chunk-1', profile=profile, height=height,
                            previous=previous, **refs))
    require(previous == obj['target']['root'], 'History link mismatch')
    return raw, previous


def atomic(path, data):
    stage = path.with_suffix('.tmp')
    with stage.open('wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    stage.replace(path)


def reserve(path, size, limit):
    # Single writer per file. Charge before I/O, including interrupted attempts.
    used = int(path.read_text()) if path.exists() else 0
    require(0 <= used <= limit - size, 'Payload limit reached')
    atomic(path, str(used + size).encode())


def exact(sock, size):
    data = bytearray()
    while len(data) < size:
        part = sock.recv(size - len(data))
        if not part:
            raise OSError('Source unavailable')
        data.extend(part)
    return bytes(data)


def get(port, request, length):
    with socket.create_connection((HOST, port), timeout=3) as channel:
        channel.sendall(request)
        return exact(channel, length)


def length(index):
    return min(BLOCK, SIZE - index * BLOCK)


@contextmanager
def serve(root, *, upstream=None, limit=4 * SIZE):
    """Serve just one pinned object or forward to one lab peer, never arbitrary URLs."""
    require((root / 'choice').read_bytes() == b'on', 'Sharing off')
    if upstream is None:
        data = (root / 'history.json.xz').read_bytes()
        inspect(data)
    sent = []

    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.settimeout(3)
            try:
                request = exact(self.request, 17)
                index = request[16]
                n = length(index)
                if n <= 0 or (root / 'choice').read_bytes() != b'on':
                    return
                reserve(root / 'outbound', n, limit)
                if upstream is None:
                    piece = data[index * BLOCK:index * BLOCK + n]
                else:
                    reserve(root / 'inbound', n, limit)
                    piece = get(upstream, request, n)
                if (root / 'choice').read_bytes() != b'on':
                    return
                self.request.sendall(piece)
                sent.append([request[:16].hex(), index, sha(piece)])
            except (ValueError, OSError):
                return

    with socketserver.TCPServer((HOST, 0), Handler) as server:
        worker = Thread(target=server.serve_forever, args=(0.01,))
        worker.start()
        try:
            yield server.server_address[1], sent
        finally:
            server.shutdown()
            worker.join()
            log = root / 'sent.json'
            prior = json.loads(log.read_bytes()) if log.exists() else []
            atomic(log, json.dumps(prior + sent).encode())


def receive(root, port, catalog, *, allowance=2 * SIZE, disk=SIZE):
    require(len(catalog) == 13 and sha(''.join(catalog).encode()) == CATALOG,
            'Unexpected chunk catalog')
    require(disk >= SIZE, 'Proof larger than disk allowance')
    start = perf_counter()
    token = secrets.token_bytes(16)
    part = root / 'progress'
    offset = part.stat().st_size if part.exists() else 0
    require(offset <= SIZE, 'Unexpected partial file')
    reused = 0
    reads = []
    with part.open('a+b') as f:
        f.seek(0)
        for i, digest in enumerate(catalog):
            n = length(i)
            existing = f.read(n)
            if len(existing) == n and sha(existing) == digest:
                reused += n
                continue
            f.seek(i * BLOCK)
            f.truncate()
            reserve(root / 'inbound', n, allowance)
            piece = get(port, token + bytes([i]), n)
            require(sha(piece) == digest, 'Corrupt chunk')
            f.write(piece)
            f.flush()
            os.fsync(f.fileno())
            reads.append([token.hex(), i, digest])
    blob = part.read_bytes()
    raw, tip = inspect(blob)
    part.replace(root / 'history.json.xz')
    atomic(root / 'history.json', raw)
    evidence = dict(archive_sha256=sha(blob), raw_sha256=sha(raw), root=tip,
                    receipt=RECEIPT, height=7, transaction=TX, native_replay=False,
                    resumed_bytes=reused, bytes_received=sum(length(i) for _, i, _ in reads),
                    elapsed_ms=round((perf_counter() - start) * 1000), reads=reads)
    atomic(root / 'received.json', json.dumps(evidence, indent=2).encode())
    return evidence


def refused(action, reason):
    try:
        action()
    except (OSError, ValueError) as exc:
        require(reason in str(exc), 'Unexpected refusal: ' + str(exc))
    else:
        raise ValueError('Expected refusal: ' + reason)


def participant(where):
    where.mkdir()
    atomic(where / 'choice', b'off')
    refused(lambda: enter(where), 'Sharing off')
    atomic(where / 'choice', b'on')
    return where


def enter(root):
    with serve(root):
        pass


def transfer(root, name, catalog, destination, sends, serving, relay=None):
    fresh = root / name
    before = len(sends)
    subprocess.run([sys.executable, '-I', '-B', __file__, str(fresh),
                    '--receive', str(destination)], input=json.dumps(catalog),
                   text=True, check=True, timeout=30, cwd=root)
    evidence = json.loads((fresh / 'received.json').read_bytes())
    reads = evidence.pop('reads')
    require(len(reads) == 13 and reads == sends[before:], 'Unmatched mirror reads')
    if relay is not None:
        require(relay == reads, 'Unmatched relay reads')
    require(evidence['bytes_received'] == SIZE and evidence['resumed_bytes'] == 0,
            'Unexpected cache')
    return dict(route=name, serving=serving, matched_chunks=len(reads), **evidence)


def trial(root, *, reopen=None):
    root.mkdir(mode=0o700)
    source = participant(root / 'publisher')
    mirror = participant(root / 'mirror')
    blob = SOURCE.read_bytes()
    inspect(blob)
    catalog = [sha(blob[i:i + BLOCK]) for i in range(0, SIZE, BLOCK)]
    atomic(source / 'history.json.xz', blob)
    del blob
    # Interrupt a real transfer at the inbound cap. Reopening cannot reset the cap.
    with serve(source) as (origin, sent):
        def bounded():
            return receive(mirror, origin, catalog, allowance=3 * BLOCK)
        refused(bounded, 'Payload limit')
        refused(bounded, 'Payload limit')
        require(len(sent) == 3, 'Retry consumed more traffic')
        # A partial trailing write is not verified progress. Discard it on resume.
        with (mirror / 'progress').open('ab') as f:
            f.write(b'interrupted')
        resumed = receive(mirror, origin, catalog)
        require(resumed['resumed_bytes'] == 3 * BLOCK and len(sent) == 13, 'Bad resume')
    atomic(source / 'choice', b'off')
    (source / 'history.json.xz').unlink()
    # No source socket remains. Open the copied archive in a new server.
    atomic(mirror / 'choice', b'paused')
    refused(lambda: enter(mirror), 'Sharing off')
    atomic(mirror / 'choice', b'on')
    if reopen:
        reopen(mirror)
    outcomes = []
    with serve(mirror, limit=3 * SIZE) as (port, sends):
        outcomes.append(transfer(root, 'direct', catalog, port, sends, 'mirror'))
        for name in ('relay-a', 'relay-b'):
            relay = participant(root / (name + '-server'))
            with serve(relay, upstream=port) as (hop, forwarded):
                outcomes.append(transfer(root, name, catalog, hop, sends, 'mirror', forwarded))
        refused(lambda: get(port, bytes(17), BLOCK), 'Source unavailable')
    require(int((mirror / 'outbound').read_text()) == 3 * SIZE, 'Cap mismatch')
    with serve(mirror, limit=3 * SIZE) as (reopened, attempts):
        refused(lambda: get(reopened, bytes(17), BLOCK), 'Source unavailable')
        require(not attempts, 'Outbound limit lost')
    atomic(mirror / 'choice', b'off')
    refused(lambda: enter(mirror), 'Sharing off')
    missing = root / 'swap-direct-recovery'
    missing.mkdir()
    try:
        receive(missing, reopened, catalog)
    except ConnectionRefusedError:
        require(not (missing / 'history.json.xz').exists(), 'Unexpected cache hit')
    else:
        raise ValueError('Unexpected source')
    refused(lambda: receive(missing, reopened, catalog, disk=SIZE-1), 'disk allowance')
    bad = participant(root / 'bad')
    atomic(bad / 'history.json.xz', b'x' * SIZE)
    refused(lambda: enter(bad), 'Wrong archive')
    # Refuse corrupt content arriving in transit without promoting it.
    corrupt = root / 'corrupt'
    corrupt.mkdir()
    class Corrupt(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.settimeout(3)
            exact(self.request, 17)
            self.request.sendall(bytes(BLOCK))

    with socketserver.TCPServer((HOST, 0), Corrupt) as fault:
        fault.timeout = 5
        worker = Thread(target=fault.handle_request)
        worker.start()
        refused(lambda: receive(corrupt, fault.server_address[1], catalog), 'Corrupt chunk')
        worker.join()
    require(not (corrupt / 'history.json.xz').exists() and
            (corrupt / 'progress').stat().st_size == 0, 'Corrupt chunk promoted')
    # The prior receiver becomes the only copy serving. The stopped mirror stays off.
    second = root / 'direct'
    atomic(second / 'choice', b'on')
    if reopen:
        reopen(second)
    with serve(second) as (port, sends):
        recovered = receive(missing, port, catalog)
        require(recovered['reads'] == sends and len(sends) == 13, 'Recovery mismatch')
        for name in ('swap-relay-a', 'swap-relay-b'):
            relay = participant(root / (name + '-server'))
            with serve(relay, upstream=port) as (hop, forwarded):
                outcomes.append(transfer(root, name, catalog, hop, sends, 'direct', forwarded))
        reads = recovered.pop('reads')
        outcomes.insert(3, dict(route='swap-direct-recovery', serving='direct',
                                matched_chunks=len(reads), **recovered))
    atomic(second / 'choice', b'off')
    refused(lambda: enter(mirror), 'Sharing off')
    for outcome in outcomes:
        received = json.loads((root / outcome['route'] / 'received.json').read_bytes())
        delivered = json.loads((root / outcome['serving'] / 'sent.json').read_bytes())
        token = received['reads'][0][0]
        require(received['reads'] == [r for r in delivered if r[0] == token],
                'Missing persisted route observations')
    report = dict(scope='loopback TCP only', cold_export_before_serve=bool(reopen), source_stopped=True, field_verified=False,
                  matched_transfers=len(outcomes), resume_ms=resumed['elapsed_ms'],
                  resumed_bytes=resumed['resumed_bytes'], routes=outcomes)
    atomic(root / 'report.json', json.dumps(report, indent=2).encode())
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--receive', type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.receive is None:
        trial(args.output.resolve())
    else:
        args.output.mkdir(mode=0o700)
        receive(args.output.resolve(), args.receive, json.load(sys.stdin))
