"""Suspend only the Chromium renderers of the child lab's dedicated seats profile."""
import asyncio
import os
from pathlib import Path
import psutil
import signal
import time
from contextlib import ExitStack
from edge import require
from trial import load


def descendants(pid):
    return [p.pid for p in psutil.Process(pid).children(recursive=True)]


def renderers(signer,kit,run):
    marker=os.fsencode('--user-data-dir='+str(run/'data/chain/seats'))
    targets=[]
    owners=[]
    for pid in set(descendants(signer.pid)):
        proc=Path('/proc')/str(pid)
        try:
            args=[os.fsencode(x) for x in psutil.Process(pid).cmdline()]
            if (proc/'exe').samefile(kit/'chromium'):
                if marker in args and not any(x.startswith(b'--type=') for x in args):
                    owners.append(pid)
                if b'--type=renderer' in args:
                    targets.append(pid)
        except FileNotFoundError:
            continue
    require(len(owners)==1,'Ambiguous disposable profile')
    targets=sorted(set(targets).intersection(descendants(owners[0])))
    require(signer.poll() is None and len(targets)>=3,'Dedicated seat renderers unavailable')
    return targets


async def interrupt(signer,kit,run,post):
    spool=run/'spool'
    feed=spool/'out/feed'
    before=load(feed)
    require(not before['closed'] and before['pending'] is None and not any((spool/'in').iterdir()),
            'Need a quiet live disposable room')
    with ExitStack() as stack:
        targets=renderers(signer,kit,run)
        handles=[os.pidfd_open(pid) for pid in targets]
        for fd in handles:
            stack.callback(os.close,fd)
        require(set(targets)==set(renderers(signer,kit,run)),'Changed seat processes')
        started=time.monotonic()
        for fd in handles:
            signal.pidfd_send_signal(fd,signal.SIGSTOP)
            stack.callback(signal.pidfd_send_signal,fd,signal.SIGCONT)
        print('UNAVAILABLE seat profile renderers',len(handles))
        async with asyncio.timeout(42):
            while not load(feed)['closed']:
                require(signer.poll() is None,'Unclean controller exit')
                await asyncio.sleep(.2)
        elapsed=time.monotonic()-started
        require(27<elapsed<43 and load(feed)['online']==0,'Unexpected pulse closure')
        code,_=await post('turn')
        require(code==503 and not any((spool/'in').iterdir()),'Admitted while unavailable')
        require(load(feed)['entries']==before['entries'],'New certificate without quorum')
        print('CLOSED after',round(elapsed,3),'s, turn 503, tip unchanged')
    require(await asyncio.to_thread(signer.wait,300)==0,'No clean drain')
    subprocess_check(kit,'sealed')
    require(load(feed)['entries']==before['entries'] and load(feed)['closed'],'Stale handoff')


def subprocess_check(kit,action):
    import subprocess
    subprocess.run([kit/'run',action],cwd=kit,check=True)
