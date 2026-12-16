"""Single-process TEST drill only. Drain the third browser before admitting one queued offer."""
import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
import sys
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'restart'))
import service
from drill import drain, resume
from exercise import raw


async def run(kit, trial, chromium):
    lab, consume = service.laboratory, service.consume
    spool = trial/'spool'
    out = spool/'out'
    args=SimpleNamespace(kit=kit,state=trial/'room',chromium=chromium,action='resume',exchange=spool)

    @asynccontextmanager
    async def observe(*a,**kw):
        async with lab(*a,**kw) as current:
            nonlocal panels
            panels=current[1]
            yield current

    async def before(page,saved,folder,*rest):
        if (trial/'pause').exists():
            (trial/'pause').unlink()
            tip=saved['states'][-1]['tip']
            pin=await drain(panels[2])
            if await page.evaluate("call(active.slice(0,2),'ping_seat')")!=[tip,tip]:
                raise ValueError('Incorrect surviving seats')
            original=json.loads((out/'feed').read_bytes())
            paused=dict(original,online=2,closed=True,until=0,pending=None)
            service.write(out/'feed',raw(paused))
            print('Paused before admission',len(original['entries']),json.loads((folder/'inbox').read_bytes())['id'])
            try:
                async with asyncio.timeout(150):
                    while not (trial/'return').exists():
                        await asyncio.sleep(.2)
                    (trial/'return').unlink()
            finally:
                await resume(panels[2],saved['doc'],pin,'seat-c')
                if await page.evaluate("call(active,'ping_seat')")!=[tip]*3:
                    raise ValueError('Quorum did not reconcile')
                print('Three seats reconciled',tip)
                service.write(out/'feed',raw(original))
        return await consume(page,saved,folder,*rest)

    panels=None
    service.laboratory,service.consume=observe,before
    try:
        await service.operate(args)
    finally:
        service.laboratory,service.consume=lab,consume


if __name__=='__main__':
    asyncio.run(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]))
