"""Historical proof delivery only. No upstream, credential loader or public bind."""
from contextlib import closing
import asyncio
import sqlite3
import stat
import time
from aiohttp import web

MAX = 1 << 20


def inventory(path, keys, requests, budget):
    """One new file per independent, approved export. No replenishment on restart."""
    if (type(requests) is not int or type(budget) is not int or
            not 0 < requests < 2**53 or not 0 < budget < 2**53 or
            path.parent.stat().st_mode & 0o077):
        raise ValueError('Invalid quota or path')
    path.touch(mode=0o600, exist_ok=False)
    with closing(connect(path)) as db, db:
        db.execute('create table quota(id integer primary key, active int, remaining int, bytes int)')
        db.execute('insert into quota values(1,0,?,?)',(requests,budget))
        db.execute('create table approved(cid text primary key)')
        db.executemany('insert into approved values(?)', ((key,) for key in keys))


def connect(path):
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
        raise ValueError('Unavailable budget')
    return sqlite3.connect(path.as_uri()+'?mode=rw', uri=True, timeout=.2)


def enable(path, active):
    if type(active) is not bool:
        raise ValueError('Explicit consent required')
    with closing(connect(path)) as db, db:
        db.execute('update quota set active=? where id=1', (int(active),))


def application(public, state, authority, origin):
    from edge import linked_front as link
    link.directory(public)
    slots=asyncio.Semaphore(4)
    window=[]

    def fetch(key):
        with closing(connect(state)) as db, db:
            db.execute('begin immediate')
            if db.execute('select active from quota where id=1').fetchone() != (1,):
                raise ValueError('Stopped')
            if not db.execute('select 1 from approved where cid=?',(key,)).fetchone():
                raise web.HTTPNotFound()
            # Reserve worst-case payload before touching proof storage.
            if db.execute('update quota set remaining=remaining-1,bytes=bytes-? '
                          'where id=1 and remaining>0 and bytes>=?',(MAX,MAX)).rowcount!=1:
                raise ValueError('Budget exhausted')
        data=link.read(public/key,MAX)
        if link.cid(data)!=key:
            raise ValueError('Damaged proof')
        return data

    async def serve(req):
        key=req.match_info['key']
        if (not req.secure or req.transport.get_extra_info('sockname')[0] not in ('127.0.0.1','::1')
                or req.headers.getall('Host',[]) != [authority]
                or req.headers.getall('Origin',[]) != [origin]
                or req.raw_path not in ('/ipfs/'+key,'/ipfs/'+key+'?format=raw')
                or not link.CID.fullmatch(key) or req.can_read_body
                or any(h in req.headers for h in ('Authorization','Cookie','Transfer-Encoding',
                                                   'Upgrade','Expect','Content-Encoding'))):
            raise web.HTTPForbidden()
        now=time.monotonic()
        window[:]=[t for t in window if now-t < 1]
        if slots.locked() or len(window)>=32:
            raise web.HTTPTooManyRequests()
        window.append(now)
        async with slots:
            try:
                buf=await asyncio.to_thread(fetch,key)
            except (ValueError,OSError,sqlite3.Error):
                raise web.HTTPServiceUnavailable() from None
            return web.Response(body=buf, content_type='application/octet-stream',
                                headers={'Access-Control-Allow-Origin':origin,
                                         'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
    app=web.Application(client_max_size=1)
    app.router.add_get('/ipfs/{key}', serve, allow_head=False)
    return app
