"""Optional TEST-only successor for a lab relay. No service, signer, or installation command."""
import asyncio
import json
import math
from pathlib import Path
import sys
from aiohttp import web

sys.path.insert(0,str(Path(__file__).resolve().parent))
from capacity import Capacity, Limits, require
from edge import policy


def ongoing(directory,out,limits,*,approved_room):
    """Compose at the sole admission point in a separate lab, before #205's turn middleware.

    Keep the existing exclusive spool lock, publisher generation, verified runtime,
    fresh quorum requirement and atomic one-item inbox. Never apply on a front alone.
    """
    require(isinstance(limits,Limits) and approved_room==directory.room,'Explicit TEST room required')
    meter=Capacity(out,directory.session,limits)
    require(meter.room==approved_room,'Session mismatch')
    # Delegate all original restrictions except the demonstration block counter.
    original=policy(directory,out,math.inf,managed=True)
    budget=meter.guard
    serial=asyncio.Lock()
    @web.middleware
    async def protected(req,handler):
        if req.method=='POST':
            if serial.locked():
                raise web.HTTPTooManyRequests()
            async with serial:
                async def check_capacity(request):
                    return await budget(request,handler)
                return await original(req,check_capacity)
        response=await original(req,handler)
        if req.method=='GET' and req.path=='/feed/'+approved_room and response.status==200:
            feed=json.loads(response.body)
            try:
                status=meter.inspect()
                healthy=status['headroom'] and len(feed['entries'])==status['height']
            except (OSError,TypeError,ValueError,IndexError,KeyError,AttributeError,RecursionError):
                healthy=False
            if not healthy:
                feed.update(online=0,closed=True,until=0,renewal=None)
                return web.json_response(feed)
        return response
    return protected
