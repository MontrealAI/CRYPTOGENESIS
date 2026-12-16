"""Observe one watcher navigation before wallet creation. Never log URLs, IDs or bodies."""
import asyncio
from collections import Counter
import json
import re
import time
from urllib.parse import urlsplit

def route(url):
    part=urlsplit(url).path.split('/')[1]
    return {'current':'discovery','session':'session','feed':'feed','ipfs':'proof'}.get(part)

def error_class(message):
    match=re.search(r'net::ERR_[A-Z_]+|(?:Type|Range|Reference|Syntax|Network|Abort|Timeout|Security|Data|Operation)Error|Content Security Policy|CORS',message)
    return match[0] if match else 'other'

async def observe(page, navigate, timeout=200, label='single'):
    http, errors = Counter(), Counter()
    def response(r):
        key=route(r.url)
        if key:
            http[f'{key}/{r.status}']+=1
    def failed(r):
        key=route(r.url)
        if key:
            http[key+'/'+error_class(r.failure or '')]+=1
    def console(m):
        if m.type=='error':
            errors['console/'+error_class(m.text)]+=1
    def uncaught(exc):
        errors['page/'+error_class(str(exc))]+=1
    listeners={'response':response,'requestfailed':failed,'console':console,'pageerror':uncaught}
    for event,handler in listeners.items():page.on(event,handler)
    start=time.monotonic()
    status=[]
    elapsed=lambda:round((time.monotonic()-start)*1000)
    ready=False
    try:
        await navigate()
        deadline=time.monotonic()+timeout
        while True:
            value,stage,ready=await page.evaluate("""()=>[
                document.querySelector('#status')?.textContent||'',
                document.documentElement.dataset.joinCheck||'page',
                !!document.querySelector('#join[href]')]""")
            if not re.fullmatch(r'Connected|Checking proofs|Finality paused|Catching up · [0-9]+ / [0-9]+|',value):
                value='other'
            if not status or status[-1][1:]!=[value,stage]:
                status.append([elapsed(),value,stage])
            if ready or time.monotonic()>=deadline:
                break
            await asyncio.sleep(.05)
    finally:
        for event,handler in listeners.items():page.remove_listener(event,handler)
        print('JOIN-TRACE',json.dumps(dict(mode=label,ms=elapsed(),ready=ready,
              visible=status[-16:],http=http,errors=errors),sort_keys=True),flush=True)
    return ready
