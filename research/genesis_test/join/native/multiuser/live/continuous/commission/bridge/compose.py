"""Explicit composition at the single local admission lock."""
import asyncio
import sqlite3
from aiohttp import web
from capacity import Capacity
from edge import policy, require


def combined(directory, out, limits, pair):
    require(directory.session['pins'] == pair.pins and pair.out == out, 'Different room')
    meter = Capacity(out, directory.session, limits)
    require(meter.room == directory.room, 'Wrong room')
    legacy = policy(directory, out, None, managed=True, capacity=pair.guard)
    budget = meter.guard
    lock = asyncio.Lock()

    @web.middleware
    async def guarded(req, handler):
        release = req.path == '/turn/'+directory.room and req.headers.get('X-TEST-Turn')
        post = req.method == 'POST'
        if release or (not post and req.path != '/feed/'+directory.room):
            return await legacy(req, handler)
        if post and lock.locked():
            raise web.HTTPTooManyRequests()
        async with lock:
            try:
                pair.update()
            except (OSError, ValueError, IndexError, KeyError, TypeError, AttributeError,
                    RecursionError, sqlite3.Error) as exc:
                pair.guard.snapshot = None
                print('Admission closed', type(exc).__name__, flush=True)
            async def bounded(request):
                return await budget(request, handler)
            return await legacy(req, bounded if post else handler)
    return guarded
