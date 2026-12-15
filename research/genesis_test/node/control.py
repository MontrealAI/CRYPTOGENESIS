"""SOVEREIGN Ω NODE · unsigned TEST observer, no HTTP listener."""
import argparse
from contextlib import closing,contextmanager
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from engine import (Node, Peers, NoPeer, Stale, codec, connect, data, digest, keyless,
                    migrate, private, read, require, sha, validate_archive, wallet)
from panel import render

HOME=Path(os.environ.get('OMEGA_HOME',Path.home()/'.omega-test-node'))
BASE=HOME/'verified.sqlite'
SAMPLE=ROOT/'sample'


def write(path,raw):
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
        fd=os.open(path.parent,os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(tmp).unlink(missing_ok=True)


@contextmanager
def exclusive():
    private(HOME)
    lock=os.open(HOME,os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:
        os.close(lock)


def running():
    try:
        with exclusive():
            return False
    except BlockingIOError:
        return True


def display(stage,node=None,peers=None,**details):
    state=dict(stage=stage,updated=int(time.time()),peers=peers.health if peers else {},
               last_peer_check=peers.checked if peers else None,
               **(node.report() if node else {}),**details)
    write(HOME/'status.json',codec.canonical(state))
    for fr in (False,True):
        write(HOME/('fr.html' if fr else 'index.html'),render(state,fr).encode())


def show():
    state=read(HOME/'status.json')
    state['writer']=running()
    now=int(time.time())
    if not state.get('archive') and 'expires' in state and now>=state['expires']:
        state['stage']='stale'
    elif state['stage']=='following' and (not state['writer'] or now-state['updated']>45):
        state['stage']='no heartbeat'
    print(json.dumps(state,indent=2))
    print((HOME/'index.html').as_uri())


def install(a):
    sample=a.cmd=='setup' and not a.source
    if sample:
        feed=SAMPLE
        pins=read(feed/'pins.json')
        first,pin,head=pins['first'],pins['profile'],pins['head']
        require(not any((a.first,a.profile,a.head)),'supply all custom feed options together')
    else:
        require(all((a.source,a.profile,a.first,a.head)),'source + three independent pins required')
        first,pin,head=a.first,a.profile,a.head
        feed=a.source.resolve(strict=True)
    HOME.mkdir(mode=0o700)
    with exclusive():
        profile=read(feed/'profile.json')
        identity=dict(profile=profile,pin=pin,first=first,archive=sample,origin=head)
        with closing(connect(HOME/'building',True)) as db:
            node=Node(db,identity,getattr(a,'tx',None))
            node.sync(feed,expected=head,progress=lambda h,n:display('syncing',current=h,target=n))
            if a.cmd=='upgrade':
                migrate(node,a.journal,a.journal_sha,a.pending,a.tx)
            require(node.floor()==Node.load(db).floor(),'cold validation')
        write(HOME/'source',os.fsencode(feed))
        os.replace(HOME/'building',BASE)
        display('archive' if sample else 'stopped',node)
    show()


def follow(a):
    with exclusive(),closing(connect(BASE)) as db:
        if a.cmd=='sync':
            (HOME/'STOP').unlink(missing_ok=True)
        display('checking')
        node=Node.load(db)
        if node.identity['archive']:
            require(not a.peer,'archives never connect')
        peers=Peers(Path(a.peer[0]),a.peer[1],node.chain.chain_id) if a.peer else None
        feed=Path(os.fsdecode(data(HOME/'source',4096)))
        while True:
            if (HOME/'STOP').exists():
                display('stopped',node)
                return
            failure=None
            def progress(h,n):
                display('syncing',None,peers,current=h,target=n)
            try:
                node.sync(feed,peers=peers,progress=progress)
            except NoPeer:
                failure='peer unavailable'
            except Stale:
                failure='stale'
            except OSError:
                failure='feed unavailable'
            except (ValueError,KeyError,TypeError,AttributeError):
                failure='refused'
            if failure:
                node=Node.load(db)
            display(failure or ('archive' if node.identity['archive'] else
                    'following' if a.cmd=='follow' else 'stopped'),node,peers)
            if a.cmd=='sync':
                require(not failure,failure)
                return
            for _ in range(25):
                if (HOME/'STOP').exists():
                    break
                time.sleep(.2)


def startup(a):
    with exclusive():
        require(BASE.is_file(),'setup required')
        (HOME/'STOP').unlink(missing_ok=True)
        display('starting')
        cmd=[sys.executable,'-IB',__file__,'follow']
        if a.peer:
            cmd+=['--peer',*a.peer]
    process=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,start_new_session=True)
    for _ in range(600):
        require(process.poll() is None,'start failed')
        if read(HOME/'status.json')['stage'] not in ('starting','checking','syncing'):
            show()
            return
        time.sleep(.1)
    raise ValueError('check status for progress')


def backup(dest):
    private(dest.parent)
    with exclusive(),closing(connect(BASE)) as db:
        node=Node.load(db)
        require(not dest.exists() and not dest.is_symlink(),'choose a new backup path')
        with dest.open('xb') as f:
            f.write(BASE.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        print('SHA256',sha(dest.read_bytes()),'FLOOR',node.floor())


def restore(a):
    raw=data(a.file,256*1024**2)
    require(sha(raw)==a.sha256,'backup digest')
    HOME.mkdir(mode=0o700)
    with exclusive():
        write(HOME/'building',raw)
        with closing(connect(HOME/'building')) as db:
            node=Node.load(db)
            require(node.floor()==a.floor,'backup older than external floor or different history')
            source=SAMPLE if node.identity['archive'] else a.source
            require(source is not None,'matching current feed required')
            source=source.resolve(strict=True)
            node.sync(source)
        write(HOME/'source',os.fsencode(source))
        os.replace(HOME/'building',BASE)
        display('archive' if node.identity['archive'] else 'stopped',node)
    show()


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    for name in ['keys','verify','status','stop','setup','start','sync','follow','backup','restore','upgrade',
                 'receipt','relay','seat','possession']:
        q=sub.add_parser(name)
        if name in ('start','follow','sync'):
            q.add_argument('--peer',nargs=2,metavar=('ENROLLED_DIRECTORY','TOPOLOGY_SHA256'))
        if name in ('setup','restore','upgrade'):
            q.add_argument('--source',type=Path)
        if name in ('setup','upgrade'):
            for option in ('profile','first','head'):
                q.add_argument('--'+option)
        if name=='upgrade':
            q.add_argument('journal',type=Path)
            q.add_argument('journal_sha')
            q.add_argument('pending',type=Path)
            q.add_argument('tx')
        if name=='keys':
            q.add_argument('directory',type=Path)
        if name=='seat':
            q.add_argument('identity')
        if name=='possession':
            q.add_argument('directory',type=Path)
            q.add_argument('proposal',type=Path)
            q.add_argument('proposal_sha')
            q.add_argument('floor')
        if name=='receipt':
            q.add_argument('tx')
        if name in ('receipt','relay','backup','restore'):
            q.add_argument('file',type=Path)
        if name=='restore':
            q.add_argument('sha256')
            q.add_argument('floor')
    a=p.parse_args()
    if a.cmd=='keys':
        from enrollment import keys
        require(not a.directory.is_relative_to(ROOT) and not a.directory.is_relative_to(HOME),'separate key custody')
        return keys(a.directory)
    if a.cmd!='possession':
        keyless()
    if a.cmd=='verify':
        report,balances=validate_archive(SAMPLE)
        print('ARCHIVED TEST / TEST ARCHIVÉ · one host · signer-free replay')
        print(json.dumps(dict(report,balances=balances),indent=2))
    elif a.cmd in ('setup','upgrade'):
        install(a)
    elif a.cmd=='start':
        startup(a)
    elif a.cmd=='status':
        private(HOME)
        show()
    elif a.cmd in ('follow','sync'):
        follow(a)
    elif a.cmd=='stop':
        private(HOME)
        write(HOME/'STOP',b'')
        for _ in range(600):
            if not running():
                print('Stopped / Arrêté')
                return
            time.sleep(.1)
        raise ValueError('still stopping')
    elif a.cmd=='backup':
        backup(a.file)
    elif a.cmd=='restore':
        restore(a)
    else:
        private(HOME)
        with closing(connect(BASE)) as db,db:
            db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN')
            node=Node.load(db)
            if a.cmd=='receipt':
                raw=node.receipt(a.tx)
                with a.file.open('xb') as f:
                    f.write(raw)
                print('Verified inclusion / Inclusion vérifiée',node.seen[a.tx],sha(raw))
            elif a.cmd=='seat':
                state=node.chain.state
                label=('retired' if a.identity in state['retired_validators'] else
                       'in roster' if a.identity in state['validators'] else 'no seat')
                print('At verified height',node.chain.height,label,'· signing disabled')
            else:
                require(not node.identity['archive'],'offline sample only')
                node.authenticate(node.head,archived=False)
                if a.cmd=='relay':
                    private(a.file.parent)
                    a.file.mkdir(mode=0o700)
                    wallet.write_json(a.file/'profile.json',node.identity['profile'])
                    for h,cp,seal in db.execute('SELECT height,cp,seal FROM blocks'):
                        write(a.file/f'{h}.json',cp)
                        write(a.file/f'seal-{h}.json',seal)
                    node.authenticate(node.head,archived=False)
                    wallet.write_json(a.file/'head.json',node.head)
                else:
                    from enrollment import prove
                    prove(a,node)


if __name__=='__main__':
    os.umask(0o077)
    try:
        cli()
    except (ValueError,KeyError,TypeError,OSError,sqlite3.Error,AttributeError,RuntimeError,OverflowError) as exc:
        print('Could not verify / Vérification impossible ·',type(exc).__name__,
              str(exc)[:120] if type(exc) is ValueError else '',file=sys.stderr)
        sys.exit(1)
