"""SOVEREIGN Ω NODE · unsigned TEST observer, no HTTP listener."""
import argparse
from contextlib import closing,contextmanager
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import shutil
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from engine import (Node, Peers, NoPeer, Stale, codec, connect, data, digest, keyless,
                    migrate, private, read, require, sha, validate_archive, wallet)
from panel import render
import sources
import discovery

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
    if state['stage'] in ('following','checking','syncing','starting') and (
            not state['writer'] or not 0<=now-state['updated']<=45):
        state['stage']='no heartbeat'
    if state['stage']!='refused' and not state.get('archive') and 'expires' in state and now>=state['expires']:
        state['stage']='stale'
    print(json.dumps(state,indent=2))
    print((HOME/'index.html').as_uri())
    return state['stage']


@contextmanager
def staging():
    # Build out of sight. A failed verification leaves the requested path
    # available for retry and cannot replace an existing state directory.
    require(HOME.is_absolute() and HOME.resolve()==HOME and not HOME.exists()
            and not HOME.is_symlink(),'choose a new absolute state directory')
    stage=Path(tempfile.mkdtemp(prefix='.omega-build-',dir=HOME.parent))
    try:
        yield stage
        require(not HOME.exists() and not HOME.is_symlink(),'destination already exists')
        os.rename(stage,HOME)
        parent=os.open(HOME.parent,os.O_DIRECTORY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def transport(a,node):
    pin=node.identity.get('peer')
    if pin is not None:
        require(a.peer and a.peer[1]==pin,'supply --peer with the original approved topology')
    if not a.peer:
        return None
    require(not node.identity['archive'],'archive cannot connect')
    return Peers(Path(a.peer[0]),a.peer[1],node.chain.chain_id)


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
        feed=a.source.resolve(strict=not getattr(a,'mirror',[]))
    mirrors=getattr(a,'mirror',[])
    require(not sample or not mirrors,'sample has no mirrors')
    paths=sources.sources(feed,mirrors)
    with staging() as stage:
        for directory in paths:
            try:
                profile=read(directory/'profile.json')
                break
            except OSError:
                continue
        else:
            raise FileNotFoundError('no profile')
        identity=dict(profile=profile,pin=pin,first=first,archive=sample,origin=head)
        with closing(connect(stage/'verified.sqlite',True)) as db:
            node=Node(db,identity,getattr(a,'tx',None))
            peers=transport(a,node)
            sources.sync(node,paths,expected=head,peers=peers)
            if a.cmd=='upgrade':
                migrate(node,a.journal,a.journal_sha,a.pending,a.tx)
            require(node.floor()==Node.load(db).floor(),'cold validation')
        write(stage/'source',os.fsencode(feed))
        write(stage/'mirrors.json',codec.canonical(list(map(str,mirrors))))
    display('archive' if sample else 'stopped',node,peers)
    show()


def join():
    policy=discovery.configured()
    require(policy is not None,'no approved TEST network in this kit')
    health={}
    with staging() as stage:
        with closing(connect(stage/'verified.sqlite',True)) as db:
            node=discovery.sync(db,None,policy,health)
            require(node.floor()==Node.load(db).floor(),'cold validation')
        write(stage/'network',digest(policy).encode())
        write(stage/'status.json',codec.canonical(dict(node.report(),stage='stopped',
              updated=int(time.time()),discovery=True,feeds=health)))
    reconnect()


def reconnect():
    # The user service starts at user-manager startup. A host with lingering
    # enabled can start before graphical login. No privilege changes here.
    import re
    policy=discovery.configured()
    require(policy and data(HOME/'network')==digest(policy).encode(),'different join policy')
    require(all(re.fullmatch(r'[a-zA-Z0-9_./ -]+',str(p)) for p in (HOME,ROOT)),'installation path')
    directory=Path.home()/'.config/systemd/user'
    unit='omega-observer-'+sha(os.fsencode(HOME))[:16]+'.service'
    service=directory/unit
    content=f"""[Unit]
Description=SOVEREIGN TEST observer (no signer)
ConditionPathExists={HOME}/network
ConditionPathExists=!{HOME}/STOP

[Service]
Environment="OMEGA_HOME={HOME}"
ExecStart=/bin/bash "{ROOT}/node" resume
Restart=on-failure
RestartSec=15
NoNewPrivileges=yes
UMask=0077

[Install]
WantedBy=default.target
""".encode()
    if Path('/run/systemd/system').is_dir():
        directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        if service.exists():
            require(data(service)==content,'review previous service before replacing')
        else:
            with service.open('xb') as dest:
                dest.write(content)
        (HOME/'STOP').unlink(missing_ok=True)
        subprocess.run(['systemctl','--user','daemon-reload'],check=True)
        subprocess.run(['systemctl','--user','enable','--now',unit],check=True)
        return
    # Containers without a user manager must arrange explicit supervision.
    startup(argparse.Namespace(peer=None))


def follow(a):
    with exclusive(),closing(connect(BASE)) as db:
        # A direct foreground start clears a previous stop once. The detached
        # child inherits the parent's decision and must honor every later STOP.
        if a.cmd=='follow' and not getattr(a,'started',False):
            (HOME/'STOP').unlink(missing_ok=True)
        display('checking')
        try:
            node=Node.load(db)
            peers=transport(a,node)
            network=node.identity.get('discovery')
            if network:
                require(not peers and data(HOME/'network')==network.encode(),'missing discovery pins')
            else:
                feed=Path(os.fsdecode(data(HOME/'source',4096)))
                paths=sources.sources(feed,sources.configured(HOME))
        except Exception:
            display('refused')
            raise
        if a.cmd=='resume':
            require(network,'only joined observers may resume')
        while True:
            if (HOME/'STOP').exists():
                display('stopped',node)
                return
            failure=None
            health={}
            retained=node.report()
            def cancelled():
                return (HOME/'STOP').exists()
            def progress(h,n):
                discovery.check_stop(cancelled)
                display('syncing',None,peers,current=h,target=n,**retained)
            try:
                if network:
                    policy=discovery.configured()
                    require(policy and digest(policy)==network,'changed network')
                    discovery.sync(db,node,policy,health,progress,cancel=cancelled)
                else:
                    sources.sync(node,paths,peers=peers,progress=progress,health=health,
                                 before_commit=lambda: discovery.check_stop(cancelled))
            except discovery.Stopped:
                # Node.sync has rolled back. Never display the advanced in-memory state.
                display('stopped',None,peers,**retained)
                return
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
                    'following' if a.cmd!='sync' else 'stopped'),node,peers,feeds=health,discovery=bool(network))
            if not failure and a.cmd!='sync' and not node.identity['archive']:
                import gateway
                gateway.resume(HOME)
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
        cmd=[sys.executable,'-IB',__file__,'follow','--started']
        if a.peer:
            cmd+=['--peer',*a.peer]
    process=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,start_new_session=True)
    for _ in range(600):
        require(process.poll() is None,'start failed. Check the feed and supply the original --peer if enrolled')
        if read(HOME/'status.json')['stage'] not in ('starting','checking','syncing'):
            state=show()
            require(state in ('archive','following'),'observer running but verification unavailable')
            return
        time.sleep(.1)
    raise ValueError('check status for progress')


def backup(dest):
    private(dest.parent)
    with exclusive(),closing(connect(BASE)) as db:
        node=Node.load(db)
        require(BASE.stat().st_size<=256*1024**2,'backup exceeds restore limit')
        require(not dest.exists() and not dest.is_symlink(),'choose a new backup path')
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            saved=Path(tmp)/'verified.sqlite'
            with closing(sqlite3.connect(saved)) as copy:
                db.backup(copy)
                require(Node.load(copy).floor()==node.floor(),'backup readback failed')
            os.link(saved,dest)
            parent=os.open(dest.parent,os.O_DIRECTORY)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)
        print('SHA256',sha(dest.read_bytes()),'FLOOR',node.floor())


def restore(a):
    raw=data(a.file,256*1024**2)
    require(sha(raw)==a.sha256,'backup digest')
    with staging() as stage:
        write(stage/'verified.sqlite',raw)
        with closing(connect(stage/'verified.sqlite')) as db:
            node=Node.load(db)
            require(node.floor()==a.floor,'backup older than external floor or different history')
            if 'discovery' in node.identity:
                policy=discovery.configured()
                require(policy and not (a.source or a.peer or a.mirror),'original network required')
                discovery.sync(db,node,policy,{})
                require(node.floor()==Node.load(db).floor(),'restore readback failed')
                write(stage/'network',digest(policy).encode())
                write(stage/'status.json',codec.canonical(dict(node.report(),stage='stopped',
                    updated=int(time.time()),discovery=True)))
                return
            source=SAMPLE if node.identity['archive'] else a.source
            require(source is not None,'matching current feed required')
            source=source.resolve(strict=not getattr(a,'mirror',[]))
            peers=transport(a,node)
            mirrors=getattr(a,'mirror',[])
            require(not node.identity['archive'] or not mirrors,'archive has no mirrors')
            sources.sync(node,sources.sources(source,mirrors),peers=peers)
            require(node.floor()==Node.load(db).floor(),'restore readback failed')
        write(stage/'source',os.fsencode(source))
        write(stage/'mirrors.json',codec.canonical(list(map(str,mirrors))))
    display('archive' if node.identity['archive'] else 'stopped',node,peers)
    show()


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    for name in ['move','join','resume','keys','verify','status','stop','setup','start','sync','follow','backup','restore','upgrade',
                 'receipt','relay','seat','possession']:
        q=sub.add_parser(name)
        if name=='follow':
            q.add_argument('--started',action='store_true',help=argparse.SUPPRESS)
        if name in ('resume','start','follow','sync','setup','upgrade','restore','possession','relay'):
            q.add_argument('--peer',nargs=2,metavar=('ENROLLED_DIRECTORY','TOPOLOGY_SHA256'))
        if name in ('setup','restore','upgrade'):
            q.add_argument('--source',type=Path)
            q.add_argument('--mirror',type=Path,action='append',default=[])
        if name in ('setup','upgrade'):
            for option in ('profile','first','head'):
                q.add_argument('--'+option)
        if name=='upgrade':
            q.add_argument('journal',type=Path)
            q.add_argument('journal_sha')
            q.add_argument('pending',type=Path)
            q.add_argument('tx')
        if name=='move':
            q.add_argument('directory',type=Path)
            q.add_argument('step',choices=['prepare','inspect','prove'])
            q.add_argument('confirmation',nargs='?')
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
    if a.cmd=='move':
        from handover import guided
        if a.step=='inspect':
            keyless()
        print(json.dumps(guided(a)))
        return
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
    elif a.cmd=='join':
        join()
    elif a.cmd=='start':
        if (HOME/'network').exists():
            require(not a.peer,'network already pinned')
            reconnect()
        else:
            startup(a)
    elif a.cmd=='status':
        private(HOME)
        if show() not in ('archive','following','stopped','syncing','checking','starting'):
            sys.exit(1)
    elif a.cmd in ('resume','follow','sync'):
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
                source=Path(os.fsdecode(data(HOME/'source',4096)))
                peers=transport(a,node)
                require(not peers or 'peer' in node.identity,'enable peer checks with sync first')
                # Never export or prove against a locally cached but superseded tip.
                node.sync(source,expected=digest(node.head),peers=peers)
                if a.cmd=='relay':
                    private(a.file.parent)
                    a.file.mkdir(mode=0o700)
                    wallet.write_json(a.file/'profile.json',node.identity['profile'])
                    for h,cp,seal in db.execute('SELECT height,cp,seal FROM blocks'):
                        write(a.file/f'{h}.json',cp)
                        write(a.file/f'seal-{h}.json',seal)
                    node.sync(source,expected=digest(node.head),peers=peers)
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
