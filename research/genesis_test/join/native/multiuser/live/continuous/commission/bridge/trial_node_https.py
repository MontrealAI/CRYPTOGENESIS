"""Disposable loopback only. Never import a certificate into a real browser profile."""
import asyncio
from contextlib import closing
import errno
import hashlib
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from aiohttp import ClientSession
from playwright.async_api import async_playwright
sys.path.insert(0, str(Path(__file__).resolve().parent))
from node_https import Reader, meter, preflight, ro, serve, window
from one_origin import TX

PINS = {'/':'5e0997779f17124f0c4611276f9633ab178812cb22a858b51e10baf3c1cbd012',
        '/app.bin':'c2c9f94162dd2726e4c414ccb3bba440243455d83d46b6ff7a3051f74a4c2b93'}


def fixture(root):
    def call(*cmd):
        subprocess.run(cmd, cwd=root, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    call('openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=Local TEST only',
         '-addext','basicConstraints=critical,CA:TRUE','-keyout','ca.key','-out','ca.pem')
    call('openssl','req','-newkey','rsa:2048','-nodes','-subj','/CN=localhost','-keyout','server.key','-out','server.csr')
    (root/'ext').write_text('subjectAltName=DNS:localhost,IP:127.0.0.1,IP:::1\nbasicConstraints=critical,CA:FALSE\nextendedKeyUsage=serverAuth\n')
    call('openssl','x509','-req','-in','server.csr','-CA','ca.pem','-CAkey','ca.key','-days','1',
         '-extfile','ext','-out','server.pem')
    (root/'ca.key').unlink()
    for directory in (root/'.pki/nssdb',root/'.local/share/pki/nssdb'):
        directory.mkdir(parents=True)
        db='sql:'+str(directory)
        call('certutil','-N','-d',db,'--empty-password')
        call('certutil','-A','-n','Private TEST fixture','-t','C,,','-i','ca.pem','-d',db)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(root/'server.pem',root/'server.key')
    return ctx, ssl.create_default_context(cafile=str(root/'ca.pem'))


def totals(db):
    with closing(ro.connect(db)) as c:
        return c.execute('select active,quota.remaining,bytes,reads,static_budget.remaining,deadline '
                         'from quota,static_budget,trial').fetchone()


async def run(root,pocket,chrome):
    ctx,trust=fixture(root)
    for expiry in (False, True):
        family,host,literal=(socket.AF_INET6,'::1','[::1]') if expiry else (socket.AF_INET,'127.0.0.1','127.0.0.1')
        with socket.socket(family) as sock:
            sock.bind((host,0))
            port=sock.getsockname()[1]
            authority=f'{literal}:{port}'
            origin='https://'+authority
            state=root/('short' if expiry else 'shared')
            reader=Reader(pocket,state,authority)
            ro.inventory(state,window.approved(),36,36*ro.MAX)
            meter.prepare(state,reader.static)
            start=time.time_ns()
            end=start+(5*10**9 if expiry else window.DURATION_NS)
            window.arm(state,authority,origin,utc_window=(start,end))
            try:
                preflight(reader,dict(PINS,extra='bad'))
                raise AssertionError('unexpected pin accepted')
            except ValueError:
                pass
            ready=asyncio.Event()
            job=asyncio.create_task(serve(reader,sock,ctx,PINS,ready))
            try:
                await asyncio.wait_for(ready.wait(),5)
                async with ClientSession() as client:
                    async with client.get(origin+'/',ssl=trust) as res:
                        assert res.status==200 and hashlib.sha256(await res.read()).hexdigest()==PINS['/']
                    before=totals(state)
                    async with client.get(origin+next(iter(reader.proofs)),ssl=trust) as res:
                        assert res.status==403
                    assert totals(state)==before
                if expiry:
                    await asyncio.wait_for(asyncio.shield(job),10)
                else:
                    await pair(root,chrome,origin)
                    after=totals(state)
                    print('active, proof reads/bytes left, app reads/bytes left',after[:5],flush=True)
                    assert after[:4]==(1,18,18*ro.MAX,5)
                    assert after[4]==before[4]-2*sum(map(len,reader.static.values()))
                    assert after[5]==before[5]
                    stop=time.monotonic()
                    window.stop(state)
                    await asyncio.wait_for(asyncio.shield(job),5)
            finally:
                if not job.done():
                    window.stop(state)
                await job
            with socket.socket(family) as probe:
                assert probe.connect_ex((host,port))==errno.ECONNREFUSED
            assert not window.allowed(state,authority,origin)
            print(host,'closed ms',round((time.time_ns()-end)/1e6 if expiry else
                  (time.monotonic()-stop)*1000,1),flush=True)


async def pair(root,chrome,origin):
    with chrome.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()=='78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121'
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=str(chrome),
            env=dict(HOME=str(root),PATH=os.defpath,LANG='C.UTF-8',XDG_DATA_HOME=str(root/'.local/share')),
            args=['--disable-background-networking','--no-proxy-server'])
        async def one(fr):
            page=await browser.new_page(locale='fr-CA' if fr else 'en-CA',service_workers='block',
                **(dict(is_mobile=True,has_touch=True,viewport=dict(width=390,height=844)) if fr else {}))
            before=time.monotonic()
            await page.goto(origin+'/')
            assert await page.inner_text('#verify')==('Vérifier' if fr else 'Verify')
            await page.locator('#verify').click()
            await page.wait_for_function("['verified','failed'].includes(document.body.dataset.state)",timeout=310000)
            status=await page.inner_text('#status')
            print(status,round(time.monotonic()-before,3),flush=True)
            assert status==('Vérifié — Bloc 2 — 100 TEST reçus' if fr else 'Verified — Block 2 — 100 TEST received')
            assert await page.text_content('code')==TX
        try:
            async with asyncio.TaskGroup() as group:
                group.create_task(one(False))
                group.create_task(one(True))
        finally:
            await browser.close()


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:
        raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(Path(tmp),*map(Path,sys.argv[1:])))
