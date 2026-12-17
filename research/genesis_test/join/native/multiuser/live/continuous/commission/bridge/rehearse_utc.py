"""Two fresh processes check the same disposable state. No ports or connector."""
import asyncio
import multiprocessing
from pathlib import Path
import sys
import tempfile
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import archive_window as w


def check(args,end):
    if not w.allowed(*args):
        raise RuntimeError('Child did not observe active window')
    if end:
        async def closed():
            if time.time_ns()<end or w.allowed(*args):
                raise RuntimeError('Incorrect cutoff')
            print('Callback delay in ms', (time.time_ns()-end)/1e6)
        asyncio.run(asyncio.wait_for(w.cutoff(*args,closed),8))


if __name__=='__main__':
    ctx=multiprocessing.get_context('spawn')
    with tempfile.TemporaryDirectory() as tmp:
        args=Path(tmp)/'quota','observer.invalid','https://montrealai.github.io'
        w.ro.inventory(args[0],w.approved(),36,36*w.ro.MAX)
        now=time.time_ns()
        end=now+5*10**9
        w.arm(*args,utc_window=(now-10**9,end))
        for deadline in (None,end):
            child=ctx.Process(target=check,args=(args,deadline))
            child.start()
            child.join()
            if child.exitcode:
                raise RuntimeError('Child failed')
        if w.allowed(*args):
            raise RuntimeError('Still active')
        print('PASS two child processes, one deadline')
