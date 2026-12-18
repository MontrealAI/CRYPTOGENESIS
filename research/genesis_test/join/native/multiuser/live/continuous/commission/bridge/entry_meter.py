"""Charge the fixed bootstrap and app inventory separately from historical TEST reads."""
import asyncio
from contextlib import asynccontextmanager, closing
import hashlib
import sqlite3
from aiohttp import web
import archive_window as window

LIMIT=128*1024*1024
STORAGE=64*1024*1024


def prepare(state,files):
    if not files or sum(map(len,files.values()))>STORAGE:
        raise ValueError('Invalid static inventory size')
    with closing(window.ro.connect(state)) as db,db:
        db.execute('begin immediate')
        db.execute('create table static_budget(id integer primary key, remaining integer, reads integer)')
        db.execute('insert into static_budget values(1,?,0)',(LIMIT,))
        db.execute('create table static_files(path text primary key,size integer,digest blob)')
        db.executemany('insert into static_files values(?,?,?)',
                       ((p,len(b),hashlib.sha256(b).digest()) for p,b in files.items()))


def reserve(state,path,data):
    with closing(window.ro.connect(state)) as db,db:
        db.execute('begin immediate')
        if db.execute('select size,digest from static_files where path=?',(path,)).fetchone()!=(
            len(data),hashlib.sha256(data).digest()):
            raise ValueError('Release mismatch')
        if db.execute('update static_budget set remaining=remaining-?,reads=reads+1 '
                      'where id=1 and remaining>=? and exists(select 1 from quota where id=1 and active=1)',
                      (len(data),len(data))).rowcount!=1:
            raise ValueError('Unavailable')


@asynccontextmanager
async def admission(slots, capacity):
    # Bound both running and queued handlers. No reservation before admission.
    if capacity.locked():
        raise web.HTTPTooManyRequests()
    async with capacity:
        try:
            await asyncio.wait_for(slots.acquire(), timeout=2)
        except TimeoutError:
            raise web.HTTPTooManyRequests() from None
        try:
            yield
        finally:
            slots.release()


def application(state,authority,origin,files):
    host=origin.removeprefix('https://')
    slots=asyncio.Semaphore(4)
    capacity=asyncio.Semaphore(20)
    async def serve(req):
        if (not req.secure or req.transport.get_extra_info('sockname')[0] not in ('127.0.0.1','::1')
            or req.headers.getall('Host',[])!=[host] or req.can_read_body
            or req.raw_path not in files or req.method!='GET'
            or any(k in req.headers for k in ('Range','Cookie','Authorization','Transfer-Encoding','Upgrade'))):
            raise web.HTTPNotFound()
        async with admission(slots, capacity):
            data=files[req.raw_path]
            if not await asyncio.to_thread(window.allowed,state,authority,origin):
                raise web.HTTPServiceUnavailable()
            try:
                await asyncio.to_thread(reserve,state,req.raw_path,data)
            except (OSError,ValueError,sqlite3.Error):
                raise web.HTTPServiceUnavailable()
            if not await asyncio.to_thread(window.allowed,state,authority,origin):
                raise web.HTTPServiceUnavailable()
            mime={'/':'text/html','/gate.js':'text/javascript'}.get(req.raw_path,'application/octet-stream')
            return web.Response(body=data,content_type=mime,headers={'Cache-Control':'no-store',
                'Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff'})
    app=web.Application(client_max_size=1)
    app.router.add_get('/{path:.*}',serve,allow_head=False)
    return app
