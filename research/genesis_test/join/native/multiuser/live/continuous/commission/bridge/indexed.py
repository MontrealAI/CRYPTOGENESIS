"""Local recovery adapter. Never interpret an index hit as finality."""
import json
import re
from aiohttp import web
from proofs import raw, cid, check

TX = re.compile('[0-9a-f]{64}')
CID = re.compile('bafkrei[a-z2-7]{52}')


class Replica:
    """Resolve archived components by their public CID, one native row at a time."""
    def __init__(self, archive):
        self.db = archive
        self.reads = 0
        self.lookups = 0
        self.height = 0
        self.chain = archive.pins['chain']
        # This disposable projection is reconstructible. Only the replayed
        # archive supplies data. This temporary projection is rebuilt on restart.
        with archive.db:
            archive.db.execute('CREATE TEMP TABLE IF NOT EXISTS parts(k TEXT PRIMARY KEY,h INTEGER)')
            archive.db.execute('DELETE FROM parts')
        self.advance()

    def advance(self):
        a = self.db
        while self.height < a.chain.height:
            h = self.height + 1
            with a.db:
                a.db.executemany('INSERT OR IGNORE INTO parts VALUES(?,?)',
                                 ((k,h) for k in a.objects(h)))
            self.height = h

    def locate(self, txid):
        if not TX.fullmatch(txid):
            raise KeyError(txid)
        h, _ = self.db.lookup(txid)
        self.lookups += 1
        return dict(id=txid,chain=self.chain,height=h,cid=next(iter(self.db.objects(h))))

    def read(self, key):
        if not CID.fullmatch(key):
            raise KeyError(key)
        a = self.db
        if key == a.profile_id:
            buf = raw(a.profile)
        elif key == a.pins['cid']:
            first = a.objects(1)
            chunk = json.loads(first[next(iter(first))])
            buf = raw(dict(schema='join-native-history-1',profile=a.profile_id,
                           **{k:[chunk[k]] for k in ('seals','receipts','checkpoints')}))
        else:
            row = a.db.execute('SELECT h FROM parts WHERE k=?',(key,)).fetchone()
            if not row:
                raise KeyError(key)
            buf = a.objects(row[0])[key]
        check(len(buf)<=1048576 and cid(buf)==key,'Wrong archived bytes')
        self.reads += 1
        return buf

    def middleware(self):
        @web.middleware
        async def recover(req, handler):
            if req.method=='GET' and (req.raw_path==req.path or (req.path.startswith('/ipfs/') and req.raw_path==req.path+'?format=raw')):
                if req.path.startswith('/receipt/'):
                    try:
                        row = self.locate(req.path[9:])
                    except KeyError:
                        raise web.HTTPNotFound()
                    print('LOCATED',row['id'],row['height'],flush=True)
                    return web.json_response(row,headers={'Cache-Control':'no-store'})
                if req.path.startswith('/ipfs/'):
                    try:
                        return web.Response(body=self.read(req.path[6:]),content_type='application/octet-stream')
                    except KeyError:
                        # For non-archived objects, e.g. current witness leases.
                        pass
            return await handler(req)
        return recover
