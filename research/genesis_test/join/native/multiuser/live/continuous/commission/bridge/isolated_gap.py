"""Packaged browser and real gateway with native disposable TEST seats. No installed service changes."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'sustain'),str(HERE.parent/'single_host')]
from playwright.async_api import async_playwright
from edge import entrance, require, digest, ROOT
from private_service import Binding, enroll

from trial import load




def prepare(run, kit):
    run.mkdir(mode=0o700)
    os.environ.update(HOME=str(run/'home'), JOIN_DATA=str(run/'data'), JOIN_SPOOL=str(run/'spool'))
    for sub in ['data','spool/in','spool/out','home/.pki/nssdb']:
        (run/sub).mkdir(mode=0o700, parents=True)
    for name in ('site', 'origin'):
        (run/'spool'/name).write_text('https://localhost:8765\n')
    subprocess.run(['openssl','req','-x509','-newkey','rsa:3072','-nodes','-subj','/CN=localhost',
                    '-addext','subjectAltName=DNS:localhost','-days','1',
                    '-keyout',run/'server.key','-out',run/'server.pem'],check=True,stderr=subprocess.DEVNULL)
    database = 'sql:'+str(run/'home/.pki/nssdb')
    subprocess.run(['certutil','-N','-d',database,'--empty-password'],check=True)
    subprocess.run(['certutil','-A','-d',database,'-n','private-demo','-t','C,,','-i',run/'server.pem'],check=True)
    for folder, expected in [(kit,'b34d0b34519c9146f79fd4e625e370b79b9e71d7db9e0e118196a0b07f9503d4'),
                             (kit/'client','6cf330cef6ab5b9ea9e732eee3d0407dab2162914cabf38f1c80c075acd625d5')]:
        require(digest((folder/'CONTENTS.sha256').read_bytes()) == expected, 'Kit inventory')
        subprocess.run(['sha256sum','--quiet','-c','CONTENTS.sha256'],cwd=folder,check=True)
    (run/'fresh-test-only').touch(exist_ok=False)



async def main(kit, fronts, client, run, *, sustained):
    require(sustained, 'Use fresh long lab')
    sys.path.append(str(kit/'lib'))
    prepare(run, kit)
    signer = subprocess.Popen([sys.executable,'-I','-B','-u',HERE/'native_lab.py',kit/'kit',run])
    try:
        async with asyncio.timeout(240):
            while not (run/'spool/out/feed').is_file():
                require(signer.poll() is None,'Native simulator unavailable')
                await asyncio.sleep(.2)
        room = subprocess.check_output([kit/'run','identity','https://localhost:8765'],cwd=kit).decode().strip()
        (run/'spool/room').write_text(room+'\n')
        spool = run/'spool'
        (spool/'tls').mkdir()
        for extension in ('pem','key'):
            os.link(run/('server.'+extension),spool/'tls'/('test.'+extension))
        live = kit/'repo/research/genesis_test/join/native/multiuser/live'
        sys.path[:0] = [str(live),str(live/'continuous')]
        from gateway import descriptor
        session = json.loads(descriptor(load(spool/'out/pins'),'https://localhost:8765'))
        pin = enroll(run,session,room,12)
        async with AsyncExitStack() as stack:
            services = await stack.enter_async_context(AsyncExitStack())
            directory = await entrance(services,kit,fronts,client,run,installed=Binding(run,spool,pin))
            from wallets import new,quote,balance,verify
            def rows():
                return load(spool/'out/feed')['entries']
            async def create(lang,port):
                p,url=await new(browser,lang,pin)
                p.set_default_timeout(300000)
                await p.goto(url.replace(':8871',':'+str(port)))
                await p.click('#join[href]')
                await p.click('#create')
                await p.click('#get:enabled')
                await balance(p,100)
                print('GRANT',len(rows()),port)
                return p
            async def transfer(p,amount,after):
                await quote(p,amount)
                await p.click('#send')
                await balance(p,after)
                print('TRANSFER',len(rows()),after,await verify(p))
            require(len(rows())==1,'Initial height')
            await services.aclose()
            require(not os.listdir(spool/'in') and load(spool/'out/feed')['pending'] is None,'Unresolved submission')
            before=rows()
            version=directory.version
            (spool/'PAUSE').touch(exist_ok=False)
            require(load(run/'directory/policy')==dict(room=room,ceiling=12),'Policy drift')
            services = await stack.enter_async_context(AsyncExitStack())
            binding=Binding(run,spool,pin)
            from unittest.mock import patch
            from capacity import Limits, Capacity
            from proofs import Pair
            from compose import combined
            pair=Pair(run/'proofs',spool/'out',session['pins'])
            stack.callback(pair.close)
            pair.update()
            limits=Limits(8,1000,256<<20,32<<20,1<<20,2048)
            def successor(d,out,ceiling,managed,*,capacity=None):
                require(managed and ceiling==12 and out==spool/'out' and capacity is None,'Unexpected binding')
                return combined(d,out,limits,pair)
            with patch('edge.policy',successor):
                directory=await entrance(services,kit,fronts,client,run,installed=binding)
            require(digest(directory.trust)==pin and directory.version>version,'Route renewal')
            print('REOPENED both fronts and shared relay, same trust pin')
            (spool/'PAUSE').unlink()
            from warmup import exercise as warmup
            await warmup(run,room,pair,rows,Capacity(spool/'out',session,limits))
            require(len(rows())==30,'Gap base')
            driver = await stack.enter_async_context(async_playwright())
            browser = await driver.chromium.launch(executable_path=str(kit/'chromium'),args=[
                '--disable-gpu','--no-proxy-server','--disable-background-networking',
                '--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
            stack.push_async_callback(browser.close)
            from long_gap import exercise
            await exercise(browser,room,pin,run,pair,services,stack,kit,fronts,client,successor,create,transfer,rows)
    finally:
        if signer is not None:
            try:
                (run/'stop').touch(exist_ok=True)
                require(signer.wait(timeout=180)==0,'Native fixture exit')
            finally:
                # Only this one-shot native lab child. No restart after failure.
                if signer.poll() is None:
                    signer.terminate()
                    try:
                        signer.wait(timeout=15)
                    except subprocess.TimeoutExpired:
                        signer.kill()
                        signer.wait(timeout=15)


if __name__=='__main__':
    os.umask(0o077)
    require(len(sys.argv)==6 and sys.argv[1] in ('--fresh-lab','--fresh-long-lab') and os.geteuid()!=0
            and __debug__ and sys.flags.isolated and sys.dont_write_bytecode, 'Use the unprivileged private lab command')
    inputs = list(map(Path,sys.argv[2:]))
    require(all(p.is_absolute() and p.resolve()==p for p in inputs), 'Use direct absolute paths')
    require(not any(Path(p).exists() for p in ('/var/lib/join-test','/var/lib/join-room','/opt/join-test')),
            'Use a separate lab guest')
    asyncio.run(main(*inputs,sustained=sys.argv[1]=='--fresh-long-lab'))
