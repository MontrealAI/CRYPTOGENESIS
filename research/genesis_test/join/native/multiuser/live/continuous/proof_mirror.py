"""Keyless, pull-only TEST archive. The remote feed is a hint, never authority."""
import argparse
import asyncio
import fcntl
import json
import os
from pathlib import Path
import tempfile
import ssl

from aiohttp import ClientSession, ClientTimeout, TCPConnector, web
from gateway import RAW, check_origin, descriptor, sha
from archive_replay import raw, cid, require, verify_archive

LIMIT = 1 << 20
PARTS = ('seals', 'receipts', 'checkpoints')


def object_path(directory, key):
    require(isinstance(key, str) and RAW.fullmatch(key), 'Invalid raw CID')
    return directory / key


def local(directory, key):
    path = object_path(directory, key)
    require(path.is_file() and not path.is_symlink(), 'Missing archived object')
    with path.open('rb') as f:
        data = f.read(LIMIT + 1)
    require(len(data) <= LIMIT and cid(data) == key, 'Damaged archived object')
    return data


def publish(path, data):
    # A failed copy cannot replace the last complete head.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


async def fetch(session, url, limit=LIMIT):
    async with session.get(url, allow_redirects=False) as response:
        require(response.status == 200, 'Proof source unavailable')
        buf = bytearray()
        async for piece in response.content.iter_chunked(65536):
            require(len(buf) + len(piece) <= limit, 'Proof resource limit')
            buf.extend(piece)
        return bytes(buf)


def prefix(manifest, height):
    return raw(dict(manifest, **{k: manifest[k][:height] for k in PARTS}))


async def pull(directory, origin, room, budget, *, context=True, transport=None):
    require(__debug__ and budget > 0, 'Require checks and a positive archive byte limit')
    check_origin(origin)
    source = origin if transport is None else transport
    check_origin(source)
    require(isinstance(room, str) and len(room) == 64 and
            all(c in '0123456789abcdef' for c in room), 'Expected room digest')
    directory.mkdir(mode=0o700, exist_ok=True)
    require(not directory.is_symlink(), 'Use a dedicated archive directory')
    with (directory / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        marker = directory / 'head'
        prior = json.loads(marker.read_bytes()) if marker.exists() else None
        if prior is not None:
            require(prior['room'] == room, 'Different archive identity')
        used = sum(p.stat().st_size for p in directory.iterdir() if RAW.fullmatch(p.name))
        require(used <= budget, 'Archive budget exceeded')
        require(context is True or (isinstance(context, ssl.SSLContext) and context.check_hostname
                                    and context.verify_mode == ssl.CERT_REQUIRED), 'Verified TLS required')
        async with ClientSession(connector=TCPConnector(ssl=context), trust_env=False,
                                 auto_decompress=False, timeout=ClientTimeout(total=20)) as session:
            session_bytes = await fetch(session, source + '/session/' + room)
            require(sha(session_bytes) == room, 'Wrong room')
            pins = json.loads(session_bytes)['pins']
            require(descriptor(pins, origin) == session_bytes, 'Wrong origin or TEST rules')
            entries = json.loads(await fetch(session, source + '/feed/' + room))['entries']
            height = len(entries)
            require(height and entries[0]['cid'] == pins['cid'], 'Wrong first block')
            root = entries[-1]['cid']
            if prior is not None:
                h = prior['height']
                require(type(h) is int and h >= 1 and height >= h and entries[h-1]['cid'] == prior['root'], 'History regression')
            pending = {}

            async def get(key):
                nonlocal used
                path = object_path(directory, key)
                if path.exists():
                    return json.loads(local(directory, key))
                if key not in pending:
                    data = await fetch(session, source + '/ipfs/' + key, min(LIMIT, budget-used))
                    require(cid(data) == key, 'Incorrect proof CID')
                    pending[key] = data
                    used += len(data)
                return json.loads(pending[key])

            m = await get(root)
            require(set(m) == {'schema', 'profile', *PARTS} and m['schema'] == 'join-native-history-1'
                    and all(isinstance(m[k], list) and len(m[k]) == height for k in PARTS), 'Manifest')
            for i, entry in enumerate(entries, 1):
                require(entry['chain'] == pins['chain'] and entry['height'] == i and
                        cid(prefix(m, i)) == entry['cid'], 'Inconsistent prefix')
            doc = await get(m['profile'])
            for part in PARTS:
                doc[part] = [await get(k) for k in m[part]]

        # Historical verification at issuance, independent of all lease and online flags.
        rows, blocks = await asyncio.to_thread(verify_archive, doc, pins, m, root)
        require(len(rows) == height, 'Height mismatch')
        require(pending.keys() <= blocks.keys(), 'Unexpected proof data')
        additions = {}
        for key, value in blocks.items():
            data = value.encode()
            require(len(data) <= LIMIT and cid(data) == key, 'Noncanonical object')
            path = object_path(directory, key)
            if path.exists():
                require(local(directory, key) == data, 'Archive mismatch')
            else:
                additions[path] = data
                if key not in pending:
                    used += len(data)
        require(used <= budget, 'Archive budget exceeded')
        for path, data in additions.items():
            publish(path, data)
        head = dict(room=room, height=height, root=root, objects=len(blocks))
        publish(marker, raw(head))
        return dict(head, added=len(additions), fetched=len(pending), stored_bytes=used)


def audit(directory, pins, root):
    """Cold replay using only local objects and independently supplied pins and root."""
    manifest = json.loads(local(directory, root))
    doc = json.loads(local(directory, manifest['profile']))
    for part in PARTS:
        doc[part] = [json.loads(local(directory, k)) for k in manifest[part]]
    rows, blocks = verify_archive(doc, pins, manifest, root)
    for key, value in blocks.items():
        require(local(directory, key) == value.encode(), 'Incomplete archive')
    return dict(height=len(rows), root=root, objects=len(blocks),
                tip=rows[-1]['receipt']['block_hash'], chain=pins['chain'],
                last=rows[-1]['ids'], certificate=rows[-1]['certificate'])


def reader(directory):
    """Loopback raw block source for replica.add_replica, with no signing or relay routes."""
    app = web.Application()

    async def proof(request):
        try:
            data = local(directory, request.match_info['key'])
        except (ValueError, OSError):
            raise web.HTTPNotFound() from None
        return web.Response(body=data, content_type='application/octet-stream')

    app.router.add_get('/ipfs/{key}', proof)
    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='action', required=True)
    copy = commands.add_parser('pull')
    copy.add_argument('directory', type=Path)
    copy.add_argument('origin')
    copy.add_argument('room')
    copy.add_argument('budget', type=int, help='maximum total CID object bytes')
    copy.add_argument('--transport', help='Optional alternate HTTPS gateway for the same canonical room')
    check = commands.add_parser('audit')
    check.add_argument('directory', type=Path)
    check.add_argument('pins', type=Path)
    check.add_argument('root')
    serve = commands.add_parser('read')
    serve.add_argument('directory', type=Path)
    serve.add_argument('port', type=int)
    args = parser.parse_args()
    if args.action == 'audit':
        print(json.dumps(audit(args.directory, json.loads(args.pins.read_bytes()), args.root)))
    elif args.action == 'pull':
        print(json.dumps(asyncio.run(pull(args.directory, args.origin, args.room, args.budget, transport=args.transport))))
    else:
        web.run_app(reader(args.directory), host='127.0.0.1', port=args.port, access_log=None)
