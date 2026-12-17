"""Run against two installed packages and a fresh source from generate.py, Debian only."""
from hashlib import sha256
from pathlib import Path
import json
import os
import signal
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

source, clean, upgrade, store, copies = map(Path, sys.argv[1:])
store.mkdir(mode=0o700)
copies.mkdir(mode=0o700)
pins = source/'pins.json'
pin = sha256(pins.read_bytes()).hexdigest()
first = json.loads((source/'target-1.json').read_bytes())
receipt = json.loads((source/first['root']).read_bytes())['receipts']
sent = {}


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *args):
        pass

    def do_GET(self):
        key = self.path.removeprefix('/ipfs/')
        if len(key)!=59 or not key.isalnum() or not (source/key).is_file():
            return self.send_error(404)
        buf = (source/key).read_bytes()
        sent.setdefault(key, []).append(len(buf))
        self.send_response(200)
        self.send_header('Content-Length', str(len(buf)))
        self.end_headers()
        self.wfile.write(buf)


def usage(path):
    objs = [f for f in path.iterdir() if f.name.startswith('bafkrei')]
    return dict(objects=len(objs), bytes=sum(f.stat().st_size for f in objs),
                allocated=sum(f.stat().st_blocks*512 for f in objs))


def log(**data):
    print(json.dumps(data), flush=True)


def observe(base, dest, origin, height, interrupt=False):
    target = source/('target-%d.json'%height)
    expected = sha256(target.read_bytes()).hexdigest()
    expected_path = copies/'expected'
    expected_path.write_text(expected)
    args = ['sh', str(base/'current/stream.sh'), 'watch', str(dest), origin, str(pins), pin, str(target),
            str(expected_path), '--receipt', receipt]
    start = time.monotonic()
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, text=True, start_new_session=True)
    try:
        for line in proc.stdout:
            row = json.loads(line)
            h = row.get('verified_height')
            if h in [1, 256, 512, 513, 514, 515]:
                log(check=h, root=row['root'])
            if interrupt and h==256:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=10)
                assert not (dest/'verified.json').exists()
                progress = json.loads((dest/'progress.json').read_bytes())
                log(interrupted=progress['height'], elapsed=round(time.monotonic()-start,3), **usage(dest))
                return
            if 'proof' in row:
                result = row
                assert row['height']==height and row['proof']['height']==1 and row['proof']['cid']==receipt
                assert row['root']==json.loads(target.read_bytes())['root']
            if row.get('status')=='paused':
                raise ValueError('Unexpected pause')
            if row.get('status')=='retained':
                assert row['expected']==expected
                proc.terminate()
                assert proc.wait(timeout=12)==0
                log(installed=base.name, store=dest.name, elapsed=round(time.monotonic()-start,3),
                    **usage(dest), **result)
                return dict(**usage(dest), **result)
        raise ValueError('Unexpected exit')
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=12)


with tempfile.TemporaryDirectory() as tmp:
    cert, key = Path(tmp)/'cert', Path(tmp)/'key'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:3072','-nodes','-subj','/CN=localhost',
        '-addext','subjectAltName=IP:127.0.0.1','-days','1','-keyout',key,'-out',cert],
        check=True, stderr=subprocess.DEVNULL)
    os.environ['SSL_CERT_FILE'] = str(cert)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    server = HTTPServer(('127.0.0.1',0), Handler)
    server.socket = ctx.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = 'https://127.0.0.1:'+str(server.server_port)
    observe(clean, store, origin, 513, True)
    a = observe(clean, store, origin, 513)
    b = observe(upgrade, store, origin, 515)
    server.shutdown()
    server.server_close()
    total = sum(sum(v) for v in sent.values())
    log(https_objects=len(sent), payload_bytes=total, repeated=sum(len(v)-1 for v in sent.values()))
    assert a['bytes']>128*1024**2 and b['read_objects']==8 and b['bytes']==total
    assert len(sent)==4*515+2 and max(map(len,sent.values()))==1

for base, folder, previous in [(clean, copies/'backup', store), (upgrade, copies/'restore', copies/'backup')]:
    folder.mkdir(mode=0o700)
    r = observe(base, folder, str(previous), 515)
    assert all(r[k]==b[k] for k in ('root','tip','first','proof','objects','bytes'))
log(result='PASS')
