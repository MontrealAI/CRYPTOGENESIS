"""One-origin historical TEST adapter. No listener, DNS, forwarding or activation."""
import asyncio
import base64
from contextlib import closing
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from types import MappingProxyType

from aiohttp import web
import entry_meter as meter

window = meter.window
ro = window.ro
HERE = Path(__file__).resolve().parent
POCKET = '699e6854f0995d0e5ebda117ec0aa3f58c8f98e0273cbb4cfbd5e0b04cdc0b4c'
TX = '2e4e536e16de5c2f5e9844fa6ad8606e6b55cd9cef687edd0084d808304e7680'


def digest(data):
    return sha256(data).hexdigest()


def inventory(pocket):
    """Extract only pinned #249 bytes. Separate proofs before serving any app asset."""
    html = pocket.read_bytes()
    if digest(html) != POCKET:
        raise ValueError('Wrong offline inventory')
    payload = html.split(b'<script id="payload" type="application/octet-stream">')[1].split(b'</script>')[0]
    raw = gzip.decompress(base64.b64decode(payload, validate=True))
    end = 4 + int.from_bytes(raw[:4], 'big')
    index = json.loads(raw[4:end])
    assets, proofs = bytearray(), {}
    manifest = []
    for path, length in index:
        chunk = raw[end:end+length]
        end += length
        if path.startswith('/ipfs/'):
            cid = 'b' + base64.b32encode(b'\x01\x55\x12\x20' + sha256(chunk).digest()).decode().lower().rstrip('=')
            if path != '/ipfs/' + cid or length > ro.MAX:
                raise ValueError('Invalid proof')
            proofs[path + '?format=raw'] = chunk
        else:
            assets.extend(chunk)
        manifest.append([path, length, digest(chunk)])
    if end != len(raw) or sorted(proofs) != ['/ipfs/'+k+'?format=raw' for k in window.approved()]:
        raise ValueError('Wrong proof set')
    packed = gzip.compress(assets, compresslevel=6, mtime=0)
    # Keep the reviewed #249 interface and replace only its offline loader.
    start = html.index(b'<script id="payload"')
    suffix = html[html.index(b'const el=s=>', html.index(b'</script><script>', start)):]
    loader = (HERE/'one_origin.js').read_bytes()
    settings = json.dumps([manifest, len(packed), digest(packed), TX], separators=(',', ':')).encode()
    page = html[:start] + b'<script>const spec=' + settings + b';\n' + loader + b'\n' + suffix
    for old, new in [
        ("connect-src 'none'", "connect-src 'self'"),
        ('OFFLINE · PRIVATE TEST', 'NODE · PRIVATE TEST'),
        ('HORS LIGNE · ESSAI PRIVÉ', 'NODE · ESSAI PRIVÉ'),
        ('Private copy · Unsigned · No network required', 'Historical TEST · Unsigned private trial'),
        ('Copie privée · Non signée · Sans connexion', 'TEST historique · Essai privé non signé'),
        ('Verify receipt', 'Verify'), ('Vérifier le reçu', 'Vérifier'),
        ('Verified · Block 2 · 100 TEST received', 'Verified — Block 2 — 100 TEST received'),
        ('Vérifié · Bloc 2 · 100 TEST reçus', 'Vérifié — Bloc 2 — 100 TEST reçus'),
        ('if(data?.height===2&&data.amount===100)', 'if(data?.height===2&&data.amount===100&&data.id===spec[3]&&data.votes===3&&progress===9)')]:
        if old.encode() not in page:
            raise ValueError('Unexpected reader source')
        page = page.replace(old.encode(),new.encode())
    return MappingProxyType({'/':page, '/app.bin':packed}), MappingProxyType(proofs)


class Reader:
    """Construct against a separately provisioned, already armed quota only."""
    load_inventory = staticmethod(inventory)

    def __init__(self, pocket, state, authority):
        self.static, self.proofs = self.load_inventory(pocket)
        self.state = state
        self.authority = authority
        self.origin = 'https://' + authority
        self.slots = asyncio.Semaphore(4)
        self.capacity = asyncio.Semaphore(20)

    def reserve(self, path):
        if path in self.static:
            meter.reserve(self.state, path, self.static[path])
            return self.static[path]
        key = path.split('/')[2].split('?')[0]
        with closing(ro.connect(self.state)) as db, db:
            db.execute('begin immediate')
            if db.execute('update quota set remaining=remaining-1,bytes=bytes-? '
                          'where id=1 and active=1 and remaining>0 and bytes>=? '
                          'and exists(select 1 from approved where cid=?)',
                          (ro.MAX, ro.MAX, key)).rowcount != 1:
                raise web.HTTPServiceUnavailable()
        return self.proofs[path]

    async def read(self, path):
        if path not in self.static and path not in self.proofs:
            raise web.HTTPNotFound()
        async with meter.admission(self.slots, self.capacity):
            async def guard():
                if not await asyncio.to_thread(window.allowed, self.state, self.authority, self.origin):
                    raise web.HTTPServiceUnavailable()
            await guard()
            try:
                data = await asyncio.to_thread(self.reserve, path)
            except (ValueError, OSError, sqlite3.Error):
                raise web.HTTPServiceUnavailable() from None
            await guard()
            return data

    async def handle(self, req):
        h = req.headers
        if (not req.secure or req.method != 'GET' or req.can_read_body
                or h.getall('Host', []) != [self.authority]
                or h.getall('Origin', []) not in ([], [self.origin])
                or any(k in h for k in ('Cookie','Authorization','Upgrade','Range',
                                          'Transfer-Encoding','Expect','Content-Encoding'))
                or (req.raw_path != '/' and h.getall('X-Sovereign-Reader', []) != ['archive-2'])):
            raise web.HTTPForbidden()
        data = await self.read(req.raw_path)
        return web.Response(body=data,content_type='text/html' if req.raw_path=='/' else 'application/octet-stream',
                            headers={'Referrer-Policy':'no-referrer','Cache-Control':'no-store',
                                     'X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff'})

    def application(self):
        app = web.Application(client_max_size=1)
        app.router.add_get('/{path:.*}',self.handle,allow_head=False)
        return app
