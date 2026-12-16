"""Run the 27-block wallet and Jobs trial using isolated WebKit validator contexts.

Only the synthetic parties share an interpreter. The run uses no native fallback.
"""
import asyncio
import hashlib
import sys
import tempfile
from pathlib import Path

import journey
from compose import build,here
sys.path.insert(0,str(here.parents[1]/'live'))
from private import prepare


def kit(root):
    files=build(root)
    prepare(root)
    assert 'const shared=sharedFixtures()' in (root/'lab.js').read_text()
    updated={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(root.rglob('*')) if p.is_file()}
    assert {name for name in updated if updated[name]!=files.get(name)}=={'lab.js','fixture.js','fixture.py'}
    return updated


async def bind(operators,entry,out):
    panel=await operators.new_page()
    panels={}
    retired=set()
    record=dict(engine=operators.version,seats={},retired=[],transport='loopback test controller')
    async def forward(name,args):
        if name not in ['seat-'+c for c in 'abcdef'] or name in retired:
            raise ValueError('Ineligible seat')
        op=args[0]
        if name not in panels:
            if args!=['seat',name]:
                raise ValueError('Unbound seat')
            page=panels[name]=await operators.new_page()
            await page.goto(entry+'/lab.html')
            await page.evaluate('window.workerRole=role();void 0')
            record['seats'][name]={}
        elif op=='seat':
            raise ValueError('Repeated enrollment')
        page=panels[name]
        if op=='close':
            await page.context.close()
            retired.add(name)
            record['retired'].append(name)
            del panels[name]
            response=True
        else:
            if op not in ('seat','bind','start','step','reopen','prove','finish'):
                raise ValueError('Unexpected command')
            response=await page.evaluate('args=>workerRole(...args)',args)
        counts=record['seats'][name]
        counts[op]=counts.get(op,0)+1
        if op!='step':
            journey.save(out/'panels.json',record)
        return response
    await panel.expose_function('seatCall',forward)
    await panel.goto(entry+'/lab.html')
    await panel.evaluate("""()=>{
      window.proxySeat=name=>{
        const send=(...args)=>seatCall(name,args)
        send.close=()=>send('close')
        return send
      }
    }""")
    return panel


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Use an empty lab destination and enable assertions')
    out=Path(sys.argv[1]).resolve()
    out.mkdir(mode=0o700)
    journey.build=kit
    with tempfile.TemporaryDirectory() as work:
        asyncio.run(journey.run(out,Path(work),isolated=True))
