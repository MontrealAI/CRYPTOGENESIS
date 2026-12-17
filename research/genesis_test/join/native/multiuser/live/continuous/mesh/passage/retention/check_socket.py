"""Exercise the actual read-only TEST mirror in a disposable, local Unix directory.

Use only the repository's archived 11-block public fixture. Never create a network
listener, vote, wallet, fresh availability assertion or remote route.
"""
import argparse
import base64
import gzip
from hashlib import sha256
import http.client
import json
import lzma
import os
from pathlib import Path
import shutil
import socket
import stat
import sys
import subprocess
from tempfile import TemporaryDirectory
import time

PACKED = 'b76a2c72b78f316bb7a757aaaf0a5a5a21f2891833805738d070bb4f60e15974'
TIP = 'bafkreidwtxw52bkphtexriq2qxxnq2atii7nalv3hrtsbquhhj2yfsw5om'
EARLY = 'bafkreigdckl6hlyckqthwcoiibc6znjg5shqh5vvvht7qxzmkzafymoalu'


def raw(x):
    return json.dumps(x, separators=(',', ':'), sort_keys=True, ensure_ascii=False, allow_nan=False).encode()


def cid(b):
    return 'b'+base64.b32encode(bytes([1,85,18,32])+sha256(b).digest()).decode().lower().rstrip('=')


def prepare(fixture, path):
    data = fixture.read_bytes()
    assert sha256(data).hexdigest() == PACKED
    original = json.loads(lzma.decompress(data))
    sizes, aliases = {}, []
    def store(value):
        b = raw(value)
        key = cid(b)
        sizes[key] = len(b)
        (path/key).write_bytes(b)
        return key
    profile = store(original['profile'])
    prev = None
    parts = ('checkpoints','receipts','seals')
    manifest = dict(profile=profile, schema='join-native-history-1', **{p:[] for p in parts})
    for h, row in enumerate(original['rows'],1):
        refs = {p:store(row[p]) for p in parts}
        prev = store(dict(schema='node-native-chunk-1', previous=prev, height=h, profile=profile, **refs))
        for p in parts:
            manifest[p].append(refs[p])
        if h == 1:
            first = store(manifest)
        else:
            aliases.append(cid(raw(manifest)))
    assert h == 11 and prev == TIP and first == original['pins']['cid']
    assert aliases[0] == EARLY and len(sizes) == 46
    target = dict(schema='node-native-target-1', first=first, height=h, root=prev,
                  tip=row['checkpoints']['statement']['block_id'], chain=original['pins']['chain'])
    return raw(target), sizes, aliases, manifest['receipts'][1]


class Client(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(10)
        self.sock.connect(self.unix)


def request(sock, path, expected=200, verb='GET'):
    client = Client('localhost')
    client.unix = str(sock)
    try:
        client.request(verb, path, headers={'Accept-Encoding':'gzip', 'Connection':'close'})
        response = client.getresponse()
        assert response.status == expected, (path, response.status)
        data = response.read(1048577)
        assert len(data) <= 1048576
        coding = response.getheader('Content-Encoding')
        assert coding in (None,'gzip')
        return gzip.decompress(data) if coding else data, len(data), coding
    finally:
        client.close()


def boot(command, run, sizes, aliases, receipt):
    service = subprocess.Popen(command+[run], stdout=subprocess.PIPE, text=True)
    try:
        sock = run/'proof.sock'
        deadline = time.monotonic()+40
        while not sock.exists():
            assert service.poll() is None and time.monotonic()<deadline, 'Mirror failed to start'
            time.sleep(.05)
        assert stat.S_ISSOCK(sock.stat().st_mode) and not sock.stat().st_mode & 0o077
        log = json.loads(service.stdout.readline())
        assert log['target']['root'] == TIP and log['current_balance'] is None
        assert log['signer'] is False and log['writes'] is False
        wire = 0
        for key in sizes:
            decoded, n, encoding = request(sock,'/ipfs/'+key+'?format=raw')
            assert len(decoded) == sizes[key] and cid(decoded) == key
            if key == receipt:
                assert encoding == 'gzip'
            wire += n
        for key in [*aliases,receipt]:
            data, _, coding = request(sock,'/ipfs/'+key)
            assert coding is None and cid(data) == key
            if key == EARLY:
                assert json.loads(data)['receipts'][-1] == receipt
        for path in ['/','/feed','/submit','/ipfs/'+cid(b'absent')]:
            request(sock,path,404)
        request(sock,'/ipfs/'+receipt,404,'POST')
        return wire
    finally:
        service.terminate()
        try:
            rc = service.wait(timeout=10)
        except subprocess.TimeoutExpired:
            service.kill()
            service.wait()
            raise
        service.stdout.close()
        assert rc == 0 and not sock.exists(), 'Service did not drain cleanly'


def check(archive,fixture,work,prepare_only):
    source,store,run = [work/name for name in ('source','store','runtime')]
    for folder in (source,store,run):
        folder.mkdir(mode=0o700)
    t, sizes, aliases, receipt = prepare(fixture,source)
    target = work/'target'
    target.write_bytes(t)
    tool = ['node', archive/'operator.mjs']
    opts = [store, str(sum(sizes.values())), target, sha256(t).hexdigest()]
    subprocess.run(tool+['copy',*opts,source], check=True)
    shutil.rmtree(source)
    if prepare_only:
        print('Prepared original h11 graph. No socket test.')
        return
    counts = [boot(tool+['serve',*opts],run,sizes,aliases,receipt) for _ in range(2)]
    assert counts[0] == counts[1] and counts[0] < sum(sizes.values())
    print(json.dumps(dict(transport='private-unix-http',serving_processes=2,
        objects_per_start=len(sizes),legacy_aliases_per_start=len(aliases),receipt=receipt,root=TIP,
        decoded_payload=sum(sizes.values()),response_payload=counts,public_access=False,field=False)))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('fixture',type=Path)
    parser.add_argument('--prepare-only',action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        check(args.archive.resolve(),args.fixture.resolve(),Path(temp).resolve(),args.prepare_only)
    if not args.prepare_only and args.archive.resolve() == Path(__file__).resolve().parent:
        subprocess.run([sys.executable, '-I', '-B', args.archive.resolve()/'check_restart.py',
                        args.fixture.resolve()], check=True, timeout=180)
