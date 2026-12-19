"""Disposable 30-minute loopback run with two separate reader processes."""
import asyncio
import errno
import multiprocessing as mp
import os
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import time
from aiohttp import ClientSession
sys.path.insert(0,str(Path(__file__).resolve().parent))
from trial_node_https import PINS,Reader,fixture,meter,pair,ro,serve,totals,window

HOST='127.0.0.1'


def child(root,pocket,port,ready):
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version=ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain(root/'server.pem',root/'server.key')
    reader=Reader(pocket,root/'quota',f'{HOST}:{port}')
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        sock.bind((HOST,port))
        asyncio.run(serve(reader,sock,tls,PINS,ready))


async def main(root,pocket,chrome):
    _,trust=fixture(root)
    state=root/'quota'
    with socket.socket() as s:
        s.bind((HOST,0))
        port=s.getsockname()[1]
    authority=f'{HOST}:{port}'
    origin='https://'+authority
    reader=Reader(pocket,state,authority)
    assert window.DURATION_NS==1_800_000_000_000
    ro.inventory(state,window.approved(),36,36*ro.MAX)
    meter.prepare(state,reader.static)
    start=time.time_ns()
    end=start+window.DURATION_NS
    window.arm(state,authority,origin,utc_window=(start,end))
    deadline=totals(state)[-1]
    print('UTC start/end ns',start,end,'deadline',deadline)
    ctx=mp.get_context('spawn')
    def mark(stage):
        print(stage,round((time.time_ns()-start)/1e9,3),totals(state),flush=True)
    async def check():
        await pair(root,chrome,origin)
    def closed():
        with socket.socket() as s:
            return s.connect_ex((HOST,port))==errno.ECONNREFUSED
    for i in (1,2):
        ready=ctx.Event()
        p=ctx.Process(target=child,args=(root,pocket,port,ready))
        p.start()
        try:
            assert await asyncio.to_thread(ready.wait,30)
            if i==2:
                assert totals(state)==prior
                mark('fresh process recovered')
            await check()
            mark('cold pair')
            prior=totals(state)
            assert prior==(1,36-i*18,(36-i*18)*ro.MAX,4*i,
                           meter.LIMIT-2*i*sum(map(len,reader.static.values())),deadline)
            if i==1:
                p.kill()
                p.join(10)
                assert p.exitcode==-9 and closed()
                mark('interruption')
                continue
            async with ClientSession() as c:
                async with c.get(origin+next(iter(reader.proofs)),ssl=trust,
                                 headers={'X-Sovereign-Reader':'archive-2'}) as resp:
                    assert resp.status==503
            assert totals(state)==prior
            mark('37th refused')
            await asyncio.sleep(max(0,(end-time.time_ns())/1e9-.25))
            assert p.is_alive() and window.allowed(state,authority,origin)
            mark('pre-expiry')
            await asyncio.to_thread(p.join,10)
            assert p.exitcode==0 and closed() and time.time_ns()>=end
            assert totals(state)==(0,*prior[1:]) and not window.allowed(state,authority,origin)
            mark('PASS closed')
        finally:
            if p.is_alive():
                window.stop(state)
                p.join(5)
                if p.is_alive():
                    p.kill()
                    p.join()


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:
        raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(main(Path(tmp),*(Path(x).resolve() for x in sys.argv[1:])))
