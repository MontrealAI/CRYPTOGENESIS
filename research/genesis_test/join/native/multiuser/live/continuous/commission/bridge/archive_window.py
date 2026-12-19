"""Linux private TEST overlay. No public bind, provider client or automatic activation."""
import asyncio
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import time
import uuid
from aiohttp import web
import read_only as ro

DURATION_NS=1800*10**9
INDEX='e468ac6c13a0db13e75827c4b8188c04aa81f1a9c1821983cfc06b70d2e8a51d'


def approved():
    data=(Path(__file__).resolve().parent.parent/'archive_trial/objects.json').read_bytes()
    if hashlib.sha256(data).hexdigest()!=INDEX:
        raise ValueError('Different archive inventory')
    return tuple(sorted(json.loads(data)))


def stamp():
    boot=str(uuid.UUID(Path('/proc/sys/kernel/random/boot_id').read_text().strip()))
    return boot,time.clock_gettime_ns(time.CLOCK_BOOTTIME)


def arm(state,authority,origin,*,utc_window=None):
    """Explicit one-shot review window. Only a new inactive 36-read archive qualifies."""
    with closing(ro.connect(state)) as db, db:
        db.execute('begin immediate')
        rows=db.execute('select cid from approved order by cid').fetchall()
        if (tuple(x[0] for x in rows)!=approved() or
            db.execute('select * from quota').fetchall()!=[(1,0,36,36*ro.MAX)]):
            raise ValueError('Wrong archive or budget')
        db.execute('create table trial(boot text,start_ns integer,authority text,origin text,stopped integer,armed_utc integer,end_utc integer,deadline integer)')
        boot,start=stamp()
        # Default is for local duration-only rehearsals. A field caller must
        # supply the approved UTC interval as integer Unix nanoseconds.
        armed=time.time_ns()
        first,end=(armed,armed+DURATION_NS) if utc_window is None else utc_window
        if not (type(first) is int and type(end) is int and
                0 < first <= armed < end <= first+DURATION_NS):
            raise ValueError('Outside approved UTC window or invalid interval')
        deadline=start+(end-armed)
        db.execute('insert into trial values(?,?,?,?,0,?,?,?)',
                   (boot,start,authority,origin,armed,end,deadline))
        db.execute('update quota set active=1 where id=1')


def stop(state):
    with closing(ro.connect(state)) as db, db:
        db.execute('begin immediate')
        db.execute('update trial set stopped=1')
        db.execute('update quota set active=0')


def allowed(state,authority,origin):
    try:
        with closing(ro.connect(state)) as db:
            row,=db.execute('select boot,start_ns,authority,origin,stopped,active,armed_utc,end_utc,deadline from trial,quota').fetchall()
        boot,now=stamp()
        return (row[0]==boot and type(row[1]) is int and 0<=now-row[1]<DURATION_NS
                and row[2:6]==(authority,origin,0,1)
                and all(type(v) is int for v in row[6:])
                and row[6]<=time.time_ns()<row[7]
                and now<row[8]==row[1]+(row[7]-row[6]))
    except (OSError,ValueError,sqlite3.Error):
        return False


def application(public,state,authority,origin):
    paths=frozenset('/ipfs/'+k+'?format=raw' for k in approved())
    app=ro.application(public,state,authority,origin)
    @web.middleware
    async def guard(req,handler):
        if req.method!='GET' or req.raw_path not in paths:
            raise web.HTTPNotFound()
        if not await asyncio.to_thread(allowed,state,authority,origin):
            raise web.HTTPServiceUnavailable()
        res=await handler(req)
        if not await asyncio.to_thread(allowed,state,authority,origin):
            raise web.HTTPServiceUnavailable()
        return res
    app.middlewares.insert(0,guard)
    return app


async def cutoff(state,authority,origin,close_listener):
    """Close the dedicated listener on expiry or stop, even without requests."""
    try:
        while await asyncio.to_thread(allowed,state,authority,origin):
            await asyncio.sleep(.2)
    finally:
        await close_listener()
        await asyncio.to_thread(stop,state)
