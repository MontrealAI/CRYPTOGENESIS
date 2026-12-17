"""Two native signer sessions in a fresh isolated lab. No machine reboot or service install."""
import argparse
import asyncio
from contextlib import AsyncExitStack
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from combined import browser, preflight, Room, check, read, wait_for, transport, Visitors
from room import digest

spec = importlib.util.spec_from_file_location('kit_trial', HERE.parent/'single_host/trial.py')
kit_trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kit_trial)


async def finish(root, process):
    (root/'done').touch()
    check(await asyncio.to_thread(process.wait,60)==0,'Public projection failed')


async def test(root, fronts, web, app, kit):
    preflight(root,fronts,web,app,kit/'chromium')
    kit_trial.prepare(root,kit)
    for name in ('verified','first','second'):
        (root/name).mkdir(mode=0o700)
    check(transport.derive(web,root/'build')==transport.STATIC,'Static build')
    signer = await kit_trial.start(kit,root,1)
    try:
        room = subprocess.check_output([kit/'run','identity','https://localhost:8765'],cwd=kit).decode().strip()
        (root/'spool/room').write_text(room+'\n')
        n = Room(root,fronts,web,app,room,8)
        async with AsyncExitStack() as stack:
            export = subprocess.Popen([sys.executable,'-I','-B',HERE/'project.py',app,
                n.out,root/'verified',digest((n.out/'pins').read_bytes())])
            stack.push_async_callback(finish,root,export)
            await wait_for(root/'target.json',export)
            await n.begin(stack)
            await transport.check_routes(root,room)
            v = Visitors(n,await browser(stack,kit/'chromium'))
            await v.claim()
            await v.exhausted()
            await v.backup(2)
            for i in range(3):
                await v.pay(v.wallets[i],5+i,7-i,84+i)
            before = v.rows
            await v.close_wallets()
            await n.services.aclose()
            current, signer = signer, None
            await kit_trial.stop(kit,current)
            print('Sealed at 7, reopening proof-only access',flush=True)
            n.versions.append(n.routes.local.version)
            await n.open(stack,False)
            await n.relay.stop()
            offline = await v.history(before[6],only_mirror=True)
            await n.relay.start()
            await asyncio.to_thread(subprocess.run,[kit/'run','verify'],cwd=kit,check=True)
            signer = await kit_trial.start(kit,root,7)
            check(v.rows==before,'Restart changed prefix')
            p = await v.restore(86)
            await v.pay(p,8,7,70)
            await p.context.close()
            final = v.rows
            check(final[:7]==before and len(set(v.repeats))==len(v.repeats)==7,'Replay mismatch')
            current, signer = signer, None
            await kit_trial.stop(kit,current)
            await n.historical(8)
            times = [await v.history(final[i],only_mirror=True) for i in (6,7)]
    finally:
        if signer is not None:
            await kit_trial.stop(kit,signer)

    def audit(folder,*args):
        return subprocess.check_output(['bash',HERE.parents[1]/'overlap/audit.sh',kit,folder,
                                       final[0]['cid'],final[-1]['cid'],*args])
    first = audit(n.out,root/'copy')
    check(first==audit(root/'copy'),'Cold proof copy divergence')
    data = json.loads(first)
    check(data['balances']==[70,84,85] and data['objects']==33,'Accounting')
    # Retain public transaction IDs and roots only.
    for block in data['blocks']:
        block.pop('claim',None)
    data.update(versions=n.versions,role='Debian TEST kit',signer_sessions=2,reboot=False,
                cold_helia_ms=times,offline_ms=offline,spend_ready_ms=v.ready_ms,
                turn_spread_ms=v.spread,repeats=7,static=transport.STATIC,field_verified=False,
                target=read(root/'target.json'))
    (root/'observations.json').write_text(json.dumps(data,indent=2)+'\n')
    print('PASS Debian kit, 8 blocks, 33 original objects, two sealed sessions')


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fresh-lab',required=True,action='store_true')
    for name in ('root','fronts','web','app','kit'):
        parser.add_argument(name,type=Path)
    asyncio.run(test(**{k:v for k,v in vars(parser.parse_args()).items() if k!='fresh_lab'}))
