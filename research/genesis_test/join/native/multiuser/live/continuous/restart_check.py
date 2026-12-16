"""Supervise the private qualification. Invoke from the live directory."""
import asyncio
import json
import sys
from pathlib import Path
from participant import run

async def restart(kit,folder,chrome,spool,control):
    from service import authenticate, rebuild
    while not (control/'restart').exists():
        await asyncio.sleep(.5)
    before=json.loads((spool/'out/feed').read_bytes())['entries']
    marker=folder/'STOP'
    marker.touch(exist_ok=False)
    async with asyncio.timeout(180):
        while True:
            try:
                state=authenticate(folder)
                break
            except ValueError:
                await asyncio.sleep(1)
    _,check,_=rebuild(state['saved'])
    assert check['cid']==before[-1]['cid']
    marker.unlink()
    proc=await asyncio.create_subprocess_exec(sys.executable,'-u',str(Path(__file__).resolve().parents[1]/'restart/service.py'),
                                             'resume',kit,folder,chrome,'--exchange',spool)
    try:
        while proc.returncode is None:
            f=json.loads((spool/'out/feed').read_bytes())
            if not f['closed'] and f['online']==3:
                assert before==f['entries']
                (control/'continued').touch(exist_ok=False)
                print('Same certified prefix after signer restart',check['height'],flush=True)
                break
            await asyncio.sleep(1)
        await proc.wait()
    finally:
        if proc.returncode is None:
            proc.terminate()
            await asyncio.wait_for(proc.wait(),240)
        assert proc.returncode==0


async def main(client,spool,chrome,kit,folder,control):
    control.mkdir(mode=0o700)
    task=asyncio.create_task(restart(kit,folder,chrome,spool,control))
    try:
        await run(client,spool,chrome,control)
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'restart'))
    asyncio.run(main(*map(Path,sys.argv[1:])))
