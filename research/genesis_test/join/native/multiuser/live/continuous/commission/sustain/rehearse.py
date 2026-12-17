"""Two-boot software rehearsal on one disposable Debian TEST guest, never a host installer."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'single_host')]
from playwright.async_api import async_playwright
from edge import entrance, require, digest, LIMIT, ROOT
from private_service import Binding, enroll

def load(path):
    return json.loads(path.read_bytes())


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
    for action in ('check','commission-room','verify'):
        subprocess.run([kit/'run',action],cwd=kit,check=True)


async def start(kit, run, height):
    signer = subprocess.Popen([kit/'run','resume'],cwd=kit)
    deadline = time.monotonic()+420
    while time.monotonic()<deadline:
        require(signer.poll() is None, 'Startup refusal')
        path = run/'spool/out/feed'
        if path.is_file():
            data = load(path)
            if data['online']==3 and data['closed'] is False and data['renewal']:
                require(len(data['entries']) == height, 'Wrong resumed height')
                return signer
        await asyncio.sleep(.4)
    await stop(kit, signer)
    raise RuntimeError('Startup timed out. Retain original state for inspection.')


async def stop(kit, signer):
    def shutdown():
        subprocess.run([kit/'run','wait'],cwd=kit,check=True)
        require(signer.poll() is None, 'Unexpected signer exit')
        signer.terminate()
        require(signer.wait(timeout=360)==0, 'Incomplete shutdown')
        subprocess.run([kit/'run','sealed'],cwd=kit,check=True)
    await asyncio.to_thread(shutdown)


async def main(kit, fronts, client, run):
    prepare(run, kit)
    signer = await start(kit, run, 1)
    try:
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
            driver = await stack.enter_async_context(async_playwright())
            browser = await driver.chromium.launch(executable_path=str(kit/'chromium'),args=[
                '--disable-gpu','--no-proxy-server','--disable-background-networking',
                '--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
            stack.push_async_callback(browser.close)
            from wallets import first, returned
            require(digest(directory.trust)==pin, 'Trust anchor changed')
            state = await first(browser, room, pin, run)
            from wallets import new, quote, balance, verify
            p,url=await new(browser,'en',pin)
            await p.goto(url)
            await p.click('#join[href]')
            await p.click('#create')
            await p.click('#get:enabled')
            await balance(p,100)
            def rows():
                return load(spool/'out/feed')['entries']
            for h in range(7,13):
                await quote(p,1)
                await p.click('#send')
                if h<12:
                    await balance(p,100-(h-6)*10)
                    await verify(p)
                else:
                    async with asyncio.timeout(180):
                        while len(rows())<12:
                            await asyncio.sleep(.25)
                require(len(rows())==h,'Unexpected height')
                print('Payment',h)
            require(await p.evaluate("async path=>(await fetch(path,{method:'POST'})).status",'/turn/'+room)==503,
                    'Limit not enforced')
            print('Height 12 closed')
            await p.context.close()
            await services.aclose()
            current,signer=signer,None
            await stop(kit,current)
            before=rows()
            version=directory.version
            (spool/'PAUSE').touch(exist_ok=False)
            from extend import extend
            extend(run,spool,room,before[-1]['cid'],12,32,apply=True)
            services = await stack.enter_async_context(AsyncExitStack())
            directory = await entrance(services,kit,fronts,client,run,installed=Binding(run,spool,pin))
            require(digest(directory.trust)==pin and directory.version>version,'Route renewal')
            print('REOPENED both fronts and shared relay, same trust pin')
            await returned(browser, room, pin, run, state, offline=True)
            await asyncio.to_thread(subprocess.run,[kit/'run','verify'],cwd=kit,check=True)
            signer = await start(kit, run, 12)
            require(load(run/'spool/out/feed')['entries']==before, 'Prefix regression')
            (spool/'PAUSE').unlink()
            await returned(browser, room, pin, run, state, offline=False)
            final = load(run/'spool/out/feed')['entries']
            require(final[:12]==before and len(final)==13 and directory.version>version, 'Continuity')
            print('ROUTE versions',version,directory.version)
    finally:
        if signer is not None:
            await stop(kit, signer)
    for source, dest, name in ((run/'spool/out',[run/'copy'],'original'),(run/'copy',[],'copy')):
        result = subprocess.check_output(['bash',ROOT/'overlap/audit.sh',kit,source,
                                         final[0]['cid'],final[-1]['cid'],*dest])
        (run/(name+'.json')).write_bytes(result)
    require((run/'original.json').read_bytes()==(run/'copy.json').read_bytes(), 'Cold replay mismatch')
    report = load(run/'original.json')
    require(report['balances']==[40,70,86] and report['objects']==53, 'Reconciliation')
    print('PASS one host, two signer sessions, 13 blocks, 53 objects, 40 / 70 / 86 TEST')


if __name__=='__main__':
    os.umask(0o077)
    require(len(sys.argv)==6 and sys.argv[1]=='--fresh-lab' and os.geteuid()!=0
            and __debug__ and sys.flags.isolated and sys.dont_write_bytecode, 'Use the unprivileged private lab command')
    inputs = list(map(Path,sys.argv[2:]))
    require(all(p.is_absolute() and p.resolve()==p for p in inputs), 'Use direct absolute paths')
    require(not any(Path(p).exists() for p in ('/var/lib/join-test','/var/lib/join-room','/opt/join-test')),
            'Use a separate lab guest')
    asyncio.run(main(*inputs))
