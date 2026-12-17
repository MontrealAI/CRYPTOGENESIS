"""Offline TEST-only migration probe on fresh copies. Never point at real user data."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic,sleep

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from qualify import opened,closed,send,TX,SIZE,HASH,elapsed

MARKER=b'NODE-migration-fixture-1'


def fingerprint(root):
    return {str(p.relative_to(root)):hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}


def graph(profile):
    return fingerprint(profile/'proofs/blocks')


def finish(api, action, **kw):
    t=monotonic()
    v=api(action,**kw)
    while v['state']=='checking':
        assert elapsed(t)<130
        sleep(.25)
        v=api()
    assert v['verified'] and v['state']=='ready' and v['objects']==46
    assert v['receipts'][2]['tx']==TX
    return v,elapsed(t)


def seed(root,run):
    root.mkdir(mode=0o700)
    (root/'fixture').write_bytes(MARKER)
    # A separate installation sentinel and the historical profile must survive.
    (root/'existing-node').write_bytes(os.urandom(32))
    profile=root/'test2'
    with opened(run,profile) as (_,api):
        api('language',language='fr')
        v,s=finish(api,'preserve',consent=True,local=True,limitMiB=64)
        port=v['port']
        status,challenge,data=send(port,'/proof/'+TX)
        assert status==200 and len(data)==SIZE and hashlib.sha256(data).hexdigest()==HASH
        ack=hashlib.sha256(challenge.encode()+data).hexdigest().encode()
        assert send(port,'/received',ack)[0]==204
        api('pause')
        closed(port)
        assert api()['deliveries']==1
    assert len(graph(profile))==46
    # Preserve test2 software without any bundled proofs to test refusal
    # after test3 has committed the new profile version.
    shutil.copytree(run.parent,root/'older',ignore=shutil.ignore_patterns('staging'))
    shutil.copytree(profile,root/'paused')
    shutil.copytree(profile,root/'stopped')
    with opened(run,root/'stopped') as (_,api):
        assert api('stop')['sharing']=='off'
    (root/'before.json').write_text(json.dumps(dict(original=fingerprint(profile),
        sentinel=hashlib.sha256((root/'existing-node').read_bytes()).hexdigest())))
    print(json.dumps(dict(seed_s=s,retained=46,delivered=1,stopped_and_paused_copies=True)),flush=True)


def verify_original(root):
    assert root.is_dir() and root.stat().st_uid==os.getuid() and root.stat().st_mode&0o077==0
    assert (root/'fixture').read_bytes()==MARKER
    before=json.loads((root/'before.json').read_bytes())
    assert fingerprint(root/'test2')==before['original']
    assert hashlib.sha256((root/'existing-node').read_bytes()).hexdigest()==before['sentinel']


def upgrade(root,run):
    verify_original(root)
    expected=graph(root/'test2')
    # Isolate a copy of the software without a bundled proof fallback. The
    # profile under examination must independently supply the original graph.
    with TemporaryDirectory(dir=root) as scratch:
        code=Path(scratch)/'code'
        shutil.copytree(run.parent,code,ignore=shutil.ignore_patterns('staging'))
        assert not (code/'app/staging').exists()
        for case in ('paused','stopped'):
            profile=root/case
            assert graph(profile)==expected
            with opened(code/'run',profile) as (_,api):
                s=api()
                assert s['language']=='fr' and s['sharing']=='off' and not s['external']
                assert not s['verified'] and not s['port'] and s['limitMiB']==64
                assert s['deliveries']==1 and s['used']==SIZE
                api('resume',409)
                v,duration=finish(api,'retain',consent=True)
                assert v['saved'] and v['sourceReads']==0 and v['sharing']=='off' and not v['port']
                assert v['deliveries']==1 and v['used']==SIZE
                print(json.dumps(dict(prior=case,source_reads=0,native_replay_s=duration,sharing='off',
                    language='fr',limit_mib=64,delivered=1)),flush=True)
            assert graph(profile)==expected
            snapshot=fingerprint(profile)
            with subprocess.Popen([root/'older/run','--test-state',profile],
                    stdout=subprocess.DEVNULL,stderr=subprocess.PIPE) as old:
                try:
                    _,reason=old.communicate(timeout=8)
                except subprocess.TimeoutExpired:
                    old.kill()
                    old.wait()
                    raise AssertionError('Older build reopened profile')
                assert old.returncode!=0 and b'Unrecognized settings' in reason
            assert snapshot==fingerprint(profile)
            with opened(run,profile) as (_,api):
                assert api()['sharing']=='off' and not api()['port']
                api('resume',409)
        # Only retire a disposable copy. An active controller must exit even
        # without an API request when package files are replaced or removed.
        for action in ('replace','remove'):
            with subprocess.Popen([code/'run','--test-state',root/'paused'],
                    stdout=subprocess.PIPE,text=True) as active:
                try:
                    assert active.stdout.readline().startswith('http://127.0.0.1:')
                    if action=='replace':
                        shutil.copy2(run,code/'next')
                        os.replace(code/'next',code/'run')
                    else:
                        (code/'run').unlink()
                    assert active.wait(timeout=8)==0
                finally:
                    if active.poll() is None:
                        active.terminate()
                        active.wait(timeout=10)
        print('PASS · older software refused both migrated copies, active controller retired on replacement and removal')
    verify_original(root)
    (root/'before-remove.json').write_text(json.dumps({c:fingerprint(root/c) for c in ('paused','stopped')}))


def after(root):
    verify_original(root)
    for c,s in json.loads((root/'before-remove.json').read_text()).items():
        assert fingerprint(root/c)==s
    print('PASS · original, sentinel and both upgraded profiles unchanged since last close')


if __name__=='__main__':
    assert __debug__ and sys.flags.isolated and sys.dont_write_bytecode and os.getuid()!=0
    os.umask(0o077)
    operation=sys.argv[1]
    root=Path(sys.argv[2]).absolute()
    assert root==root.resolve() and root.name=='node-upgrade-test'
    if operation=='after-remove':
        after(root)
    else:
        assert operation in ('seed','upgrade')
        (seed if operation=='seed' else upgrade)(root,Path(sys.argv[3]).resolve(strict=True))
