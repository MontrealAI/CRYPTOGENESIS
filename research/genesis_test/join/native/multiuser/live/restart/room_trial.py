"""Explicit private TEST only. Exercise a quiet roster while participant escrow is open."""
import json
from drill import drain,resume
from exercise import raw


def validate_parent(saved,parent,chain):
    if (not parent or parent!=saved['root'] or chain.height!=6 or
            saved['states'][-1]['stages']!=['compute']):
        raise ValueError('Wrong parent for TEST Commerce trial')
    jobs=chain.state['compute']['jobs']
    if (set(jobs)!={'fee-audit'} or jobs['fee-audit']['status']!='open' or
            jobs['fee-audit']['escrow']!=40 or not all(jobs['fee-audit'][k].startswith('guest-')
                  for k in ('sponsor','worker','reviewer','arbiter'))):
        raise ValueError('Expected a participant-funded Job')
    return jobs['fee-audit']


async def gap(page,panels,saved,exchange):
    # Never set the relay writable during this offline maintenance step.
    feed=json.loads((exchange.out/'feed').read_bytes())
    if not feed['closed'] or feed['entries'][-1]['cid']!=saved['root'] or exchange.inbox.exists():
        raise ValueError('A clean paused relay and matching checkpoint are required')
    pin=await drain(panels[2])
    tip=saved['states'][-1]['tip']
    if await page.evaluate("call(active.slice(0,2),'ping_seat')")!=[tip,tip]:
        raise ValueError('Wrong remaining seats')
    exchange.emit('feed',raw(dict(feed,online=2,closed=True,pending=None)))
    print('Two signers at original tip, writes closed',saved['root'],flush=True)
    await resume(panels[2],saved['doc'],pin,'seat-c')
    if await page.evaluate("call(active,'ping_seat')")!=[tip]*3:
        raise ValueError('Wrong resumed quorum')
    exchange.emit('feed',raw(feed))
    print('All three original tips matched after stale pin refusal',flush=True)
