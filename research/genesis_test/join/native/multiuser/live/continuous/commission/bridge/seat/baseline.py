"""Start and seal the original lab controller before changing packages."""
import asyncio,sys,os,json,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from commission import guard,enroll,require,load
from trial import start,stop
from build_controller import verify,BASE

def bind(kit,run):
    spool=run/'spool'
    room=subprocess.check_output([kit/'run','identity','https://localhost:8765'],cwd=kit).decode().strip()
    (spool/'room').write_text(room+'\n')
    (spool/'tls').mkdir()
    for extension in ('pem','key'):
        os.link(run/('server.'+extension),spool/'tls'/('test.'+extension))
    live=kit/'repo/research/genesis_test/join/native/multiuser/live'
    sys.path[:0]=[str(live),str(live/'continuous'),str(kit/'lib')]
    from gateway import descriptor
    session=json.loads(descriptor(load(spool/'out/pins'),'https://localhost:8765'))
    pin=enroll(run,session,room,12)
    (run/'disposable-test.json').write_text(json.dumps(dict(pin=pin,session=session,room=room)))
    print('DISPOSABLE BASELINE',session['pins']['cid'])

def environment(run):
    os.environ.update(HOME=str(run/'home'), JOIN_DATA=str(run/'data'), JOIN_SPOOL=str(run/'spool'))

async def baseline(kit,run):
    guard()
    require(run.resolve()==run and kit.resolve()==kit and (run/'fresh-baseline').is_file()
            and not any((run/'spool/out').iterdir()),'Only a fresh unbound lab')
    verify(kit,BASE)
    environment(run)
    subprocess.run([kit/'run','verify'],cwd=kit,check=True)
    signer=await start(kit,run,1)
    try:
        bind(kit,run)
    finally:
        await stop(kit,signer)
    (run/'baseline-sealed').touch(exist_ok=False)

if __name__=='__main__':
    asyncio.run(baseline(*map(Path,sys.argv[1:])))
