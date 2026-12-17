"""Isolated TEST receipt transport. Does not attach to live or existing profiles."""
import json
import lzma
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from qualify import opened,closed,elapsed,replay,TX,SIZE,HASH

def ready(api,action,**kw):
    start=time.monotonic()
    state=api(action,**kw)
    while state['state']=='checking':
        assert elapsed(start)<140
        time.sleep(.2)
        state=api()
    assert state['verified']
    return state

def software(run,dest):
    # Fixed package files only. Fresh profiles, no proof inputs or wallet.
    dest.mkdir()
    for item in ('bin','lib'):
        (dest/item).symlink_to(run.parent/item)
    app=dest/'app'
    app.mkdir()
    for item in ('engine','ui'):
        (app/item).symlink_to(run.parent/'app'/item)
    for item in ('pins.json','target.json','launch.py'):
        shutil.copyfile(run.parent/'app'/item,app/item)
    shutil.copy2(run,dest/'run')
    return dest/'run'

def mesh(run,source,upstream,dest):
    dest.mkdir()
    for name in ('package.json','sources.json','prepare.mjs','peer.mjs','sync.mjs',
                 'field/routes.mjs','field/transport.mjs','beacon/peer/swarm.mjs'):
        (dest/name).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source/name,dest/name)
    shutil.copyfile(HERE/'trial.mjs',dest/'trial.mjs')
    shutil.copyfile(run.parent/'app/target.json',dest/'target.json')
    modules=run.parent/'app/engine/node_modules'
    (dest/'node_modules').symlink_to(modules)
    runtime=modules/'@libp2p/utils/node_modules/protons-runtime'
    assert json.loads((runtime/'package.json').read_bytes())['version']=='7.1.2'
    (dest/'.vendor/node_modules').mkdir(parents=True)
    (dest/'.vendor/node_modules/protons-runtime').symlink_to(runtime)
    env=dict(HOME=str(dest),TMPDIR=str(dest),BEACON_MESH=str(dest),LANG='C.UTF-8')
    node=run.parent/'bin/node'
    subprocess.run([node,'prepare.mjs',upstream],cwd=dest,env=env,check=True,timeout=90)
    return node,env

def receive(run,root,label):
    start=time.monotonic()
    raw=(root/'mesh'/(label+'.json')).read_bytes()
    assert len(raw)==SIZE and replay.sha(raw)==HASH
    folder=root/('receiver-'+label)
    rx=software(run,folder)
    archive=folder/'incoming.xz'
    archive.write_bytes(lzma.compress(raw))
    replay.prepare(archive,folder/'app')
    with opened(rx,folder/'state') as (_,api):
        state=ready(api,'verify')
        assert state['sourceReads']==46 and not state['port']
        assert any(p['block']==7 and p['tx']==TX for p in state['receipts'])
    print(json.dumps(dict(receiver=label,tx=TX,rebuildAndNativeCheckSeconds=elapsed(start))),flush=True)

def main(run,source,upstream):
    assert os.getuid()!=0 and sys.flags.isolated and __debug__ and sys.dont_write_bytecode
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as d:
        root=Path(d).resolve()
        node,env=mesh(run,source,upstream,root/'mesh')
        profile=root/'sender'
        with opened(run,profile) as (_,api):
            assert api()['sharing']=='off'
            v=ready(api,'preserve',consent=True,local=True,limitMiB=64)
            assert v['port'] and v['deliveries']==0
            api('pause')
            closed(v['port'])
        cold=software(run,root/'cold')
        with opened(cold,profile) as (_,api):
            assert not api()['port']
            v=ready(api,'resume')
            assert v['port'] and v['sourceReads']==0
            with subprocess.Popen([node,'trial.mjs',str(v['port'])],env=env,cwd=root/'mesh',
                                  stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
                try:
                    for i,label in enumerate(('direct','relay-a','relay-b'),1):
                        assert select.select([proc.stdout],[],[],60)[0]
                        row=json.loads(proc.stdout.readline())
                        assert row['label']==label and row['sha256']==HASH and row['bytes']==SIZE
                        state=api()
                        assert state['deliveries']==i and state['used']==i*SIZE
                        print(json.dumps(row),flush=True)
                    api('stop')
                    closed(v['port'])
                    result,_=proc.communicate('stopped\n',timeout=45)
                    assert proc.returncode==0 and json.loads(result)=={'unavailableAfterStop':True}
                    assert api()['deliveries']==3 and api()['sharing']=='off'
                finally:
                    if proc.poll() is None:
                        proc.kill()
        # All transport peers and the sender have exited before receiver replay.
        for label in ('direct','relay-a','relay-b'):
            receive(run,root,label)
        print(json.dumps(dict(scope='single host loopback TEST',sourceReadsAfterRestart=0,
                              acknowledged=3,unavailableAfterStop=True,field=False)))

if __name__=='__main__':
    main(*map(lambda x:Path(x).resolve(),sys.argv[1:]))
