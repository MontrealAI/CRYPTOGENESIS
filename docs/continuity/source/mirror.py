"""Offline CARv1 transport for a pinned TEST receipt or six approved wallet assets.

No network, credentials, wallet state or publication. Only this exact deterministic
profile is accepted on restore. Authenticate the pins outside the mirror first.
"""
import argparse
from base64 import b32encode, b64encode
from hashlib import sha256, sha384, sha3_384
from io import BytesIO
import json
from pathlib import Path
import re

CHUNK = 262144
CAR = 'SOVEREIGN-TEST-h7-v1.car'
PROOF = 'SOVEREIGN-TEST-h7-v1.zip'
ZIP_SHA = '464c929f59d206f8088e0bb8ecc79d603b9618734180b1e9d860c4bbc5775e14'
HYBRID = 'SOVEREIGN-HYBRID-TEST-h7.zip'
HYBRID_SHA = '6804d3297c89f08c44a08022cff8c596c7d418ce41997a7207e052701e73414b'
HOST_LOSS = 'SOVEREIGN-HOST-LOSS-TEST-h7.zip'
HOST_LOSS_SHA = 'c22b74438da2b0cbf9db2906fd13ed321835f124ae06248c9dbd4a802e3366db'
ASSETS = {'index.html', 'fr.html', 'app.js', 'style.css', 'trust.json', 'verify-payment.html'}
RAW, PB = b'\x01\x55\x12\x20', b'\x01\x70\x12\x20'
# DAG-CBOR {roots:[tag42(bytes(0x00 || CIDv1))],version:1}.
HEADER = b'\xa2eroots\x81\xd8\x2a\x58\x25\0'
VERSION = b'gversion\x01'


def require(ok):
    if not ok:
        raise ValueError('unapproved content or incomplete TEST mirror')


def digest(data):
    return sha256(data).hexdigest()


def varint(n):
    return bytes([n]) if n < 128 else bytes([128 | (n & 127)]) + varint(n >> 7)


def frame(data):
    return varint(len(data)) + data


def cid(block):
    return 'b' + b32encode(block).decode().rstrip('=').lower()


def link(name, key, size):
    return b'\x12' + frame(b'\x0a' + frame(key) + b'\x12' + frame(name.encode()) + b'\x18' + varint(size))


def pack(files, directory):
    """UnixFS, SHA2-256 CIDv1, raw leaves, single level files, links before Data."""
    blocks = {}

    def add(codec, data):
        key = codec + sha256(data).digest()
        blocks[key] = data
        return key

    links = []
    for name, data in sorted(files.items()):
        size = len(data)
        require(0 < size <= 8*1024**2)
        if size <= CHUNK:
            root = add(RAW, data)
        else:
            children = []
            info = bytearray(b'\x08\x02\x18' + varint(size))
            for start in range(0, size, CHUNK):
                leaf = data[start:start+CHUNK]
                children.append(link('', add(RAW, leaf), len(leaf)))
                info.extend(b'\x20' + varint(len(leaf)))
            node = b''.join(children) + b'\x0a' + frame(bytes(info))
            root = add(PB, node)
            size += len(node)
        links.append(link(name, root, size))
    if directory:
        root = add(PB, b''.join(links) + b'\x0a\x02\x08\x01')
    else:
        require(len(files) == 1)
    chunks = [frame(HEADER + root + VERSION), frame(root + blocks.pop(root))]
    chunks.extend(frame(k + v) for k, v in blocks.items())
    return cid(root), b''.join(chunks)


def read_frame(stream):
    size = 0
    for shift in (0, 7, 14):
        b = stream.read(1)
        require(b)
        size |= (b[0] & 127) << shift
        if b[0] < 128:
            data = stream.read(size)
            require(len(data) == size > 0)
            return data
    raise ValueError('invalid section length')


def read_number(stream):
    n = 0
    for shift in range(0, 35, 7):
        b = stream.read(1)
        require(b)
        n |= (b[0] & 127) << shift
        if b[0] < 128:
            return n
    raise ValueError('invalid link size')


def children(block, kind):
    stream = BytesIO(block)
    children = []
    while (field := stream.read(1)) == b'\x12':
        p = BytesIO(read_frame(stream))
        require(p.read(2) == b'\x0a\x24')
        key = p.read(36)
        require(p.read(1) == b'\x12')
        name = p.read(read_number(p)).decode('ascii')
        require(p.read(1) == b'\x18')
        size = read_number(p)
        require(not p.read(1) and len(children) < 32)
        children.append((name, key, size))
    require(field == b'\x0a' and read_frame(stream).startswith(b'\x08'+kind) and not stream.read(1))
    return children


def archive_pin(hybrid, host_loss):
    require(not (hybrid and host_loss))
    if host_loss:
        return HOST_LOSS, HOST_LOSS_SHA
    return (HYBRID, HYBRID_SHA) if hybrid else (PROOF, ZIP_SHA)


def restore(raw, expected, wallet=None, *, hybrid=False, host_loss=False):
    """Check every section and the externally pinned root, then require an exact rebuild."""
    stream = BytesIO(raw)
    head = read_frame(stream)
    root = head[len(HEADER):len(HEADER)+36]
    require(head == HEADER + root + VERSION and cid(root) == expected and root.startswith(PB))
    blocks = {}
    while stream.tell() < len(raw):
        section = read_frame(stream)
        key, block = section[:36], section[36:]
        require(key[:4] in (PB, RAW) and key[4:] == sha256(block).digest()
                and key not in blocks and 0 < len(block) <= CHUNK and len(blocks) < 128)
        blocks[key] = block

    def content(key):
        require(key in blocks)
        if key.startswith(RAW):
            return blocks[key]
        chunks = []
        for name, leaf, size in children(blocks[key], b'\x02'):
            require(not name and leaf.startswith(RAW) and leaf in blocks and len(blocks[leaf]) == size)
            chunks.append(blocks[leaf])
        return b''.join(chunks)

    require(root in blocks)
    if wallet is None:
        filename, pin = archive_pin(hybrid, host_loss)
        files = {filename: content(root)}
        require(digest(files[filename]) == pin)
    else:
        require(not hybrid and not host_loss)
        files = {}
        for name, key, size in children(blocks[root], b'\x01'):
            require(name in ASSETS and name not in files and size <= 3*1024**2)
            files[name] = content(key)
        check_wallet(files, wallet)
    require(pack(files, wallet is not None) == (expected, raw))
    return files


def canonical(value):
    return json.dumps(value, separators=(',',':'), sort_keys=True, allow_nan=False).encode()


def commitment(domain, value):
    data = b'CRYPTOGENESIS/digest/v1\0' + domain + b'\0' + canonical(value)
    return sha384(data).hexdigest() + ':' + sha3_384(data).hexdigest()


def check_wallet(files, record):
    require(set(files) == ASSETS and set(record) ==
            {'schema','commit','origin','chain','first','profile','assets'})
    require(record['schema'] == 'sovereign.test.wallet-mirror.v1'
            and re.fullmatch('[0-9a-f]{40}', record['commit'])
            and re.fullmatch(r'https://[a-z0-9.-]+', record['origin']))
    require({name:digest(data) for name,data in files.items()} == record['assets'])
    trust = json.loads(files['trust.json'])
    require(canonical(trust) == files['trust.json'])
    require(commitment(b'wallet-network-profile-v1', trust['profile']) == record['profile']
            and commitment(b'genesis', trust['profile']['genesis']) == record['chain']
            and trust['profile']['genesis']['launch_profile'] == 'pq-only-valueless-v1'
            and 'financial_authority' not in trust['profile']['genesis']
            and 'founder_authority' not in trust['profile']['genesis'])
    require(set(trust) == {'first','profile'} and trust['profile']['chain_id'] == record['chain']
            and trust['profile']['genesis']['native_asset'] == {'symbol':'TEST','decimals':0}
            and trust['first']['statement']['height'] == 1
            and trust['first']['statement']['chain_id'] == record['chain']
            and digest(canonical(trust['first'])) == record['first'])
    sri = b64encode(sha256(files['app.js']).digest()).decode()
    for page in ('index.html', 'fr.html'):
        text = files[page].decode()
        for key, field in (('checkpoint','first'), ('profile','profile'), ('wallet-origin','origin')):
            require(f'<meta name="{key}" content="{record[field]}">' in text)
        require(f'integrity="sha256-{sri}"' in text)
    require(f'<meta name="trust" content="{digest(files["trust.json"])}">'.encode()
            in files['verify-payment.html'])


def read(path, limit):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= limit)
    return path.read_bytes()


def export(files, wallet=None, *, hybrid=False, host_loss=False):
    if wallet is None:
        filename, pin = archive_pin(hybrid, host_loss)
        require(set(files) == {filename} and digest(files[filename]) == pin)
    else:
        check_wallet(files, wallet)
    root, raw = pack(files, wallet is not None)
    require(restore(raw, root, wallet, hybrid=hybrid, host_loss=host_loss) == files)
    return root, raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['pack','restore'])
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    parser.add_argument('--cid', help='independently authenticated root required to restore')
    parser.add_argument('--wallet', type=Path, help='separate approved inventory for wallet mode')
    parser.add_argument('--inventory-sha256')
    parser.add_argument('--hybrid',action='store_true',help='select the separate wallet r5 + NODE r3 archive')
    parser.add_argument('--host-loss', action='store_true', help='select the isolated r6 relay exercise')
    args = parser.parse_args()
    require(sum((args.hybrid, args.host_loss, args.wallet is not None)) <= 1)
    require(not args.target.exists() and not args.target.is_symlink())
    wallet = None
    if args.wallet is not None:
        inventory = read(args.wallet, 8192)
        require(digest(inventory) == args.inventory_sha256)
        def unique(pairs):
            require(len(dict(pairs)) == len(pairs))
            return dict(pairs)
        wallet = json.loads(inventory, object_pairs_hook=unique)
        require(isinstance(wallet, dict))
    else:
        require(args.inventory_sha256 is None)
    if args.mode == 'pack':
        if wallet is None:
            files = {archive_pin(args.hybrid, args.host_loss)[0]:read(args.source, 8*1024**2)}
        else:
            require(not args.source.is_symlink() and {p.name for p in args.source.iterdir()} == ASSETS)
            files = {name:read(args.source/name, 2*1024**2) for name in ASSETS}
        root, raw = export(files, wallet, hybrid=args.hybrid, host_loss=args.host_loss)
        require(not args.cid or args.cid == root)
        with args.target.open('xb') as out:
            out.write(raw)
    else:
        root = args.cid
        raw = read(args.source, 16*1024**2)
        files = restore(raw, root, wallet, hybrid=args.hybrid, host_loss=args.host_loss)
        args.target.mkdir(mode=0o700)
        for name,data in files.items():
            with (args.target/name).open('xb') as out:
                out.write(data)
    print('TEST · local bytes only · no publication, liveness or finality claim')
    print('CID', root, 'CAR SHA-256', digest(raw), 'bytes', len(raw))
    for name,data in sorted(files.items()):
        print(digest(data), name)


if __name__ == '__main__':
    main()
