"""Run with python -I -B qualify.py <installed run> <chromium>. Local fixtures only."""
import contextlib
from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import lzma
import os
from pathlib import Path
import resource
import shutil
import socket
import subprocess
import sys
import tempfile
from threading import Thread
from time import monotonic, sleep

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'native'))
import replay

HOST='127.0.0.1'
TX='6585849f8ef5a27764a94d09bb02a68ee16b5164d1ce6f75f4bd9fd3a2814f41'
HASH='b5bafddc1812515c82c1ea62560b8e3aed0c840b972b57a89437dd860ae6e391'
SIZE=7246153
report={'scope':'unsigned TEST, single host, local HTTP only','tx':TX,'sha256':HASH,'routes':[]}


def send(port,path,body=None,headers=None):
    with contextlib.closing(HTTPConnection(HOST,port,timeout=30)) as link:
        link.request('GET' if body is None else 'POST',path,body,headers or {})
        response=link.getresponse()
        return response.status,response.getheader('X-Proof-Challenge'),response.read(SIZE+1)


@contextlib.contextmanager
def forward(port):
    class Relay(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_GET(self):
            assert self.path=='/proof/'+TX
            self.route(None)
        def do_POST(self):
            assert self.path=='/received' and self.headers['Content-Length']=='64'
            self.route(self.rfile.read(64))
        def route(self,body):
            status,challenge,data=send(port,self.path,body)
            self.send_response(status)
            if challenge:
                self.send_header('X-Proof-Challenge',challenge)
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            seen.append((status,len(data)))
    seen=[]
    with HTTPServer((HOST,0),Relay) as server:
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()
    assert seen==[(200,SIZE),(204,0)]


@contextlib.contextmanager
def opened(run,state,browser=None,locale='en-CA'):
    proc=subprocess.Popen([run,'--test-state',state],stdout=subprocess.PIPE,text=True)
    context=None
    try:
        url=proc.stdout.readline().strip()
        origin,token=url.split('/#')
        port=int(origin.rsplit(':',1)[1])
        def control(action='status',code=200,**kw):
            s,_,data=send(port,'/api',json.dumps(dict(action=action,**kw)).encode(),
                {'Content-Type':'application/json','Origin':origin,'Authorization':'Bearer '+token})
            assert s==code,(action,s,code)
            if s==200:
                return json.loads(data)
        assert send(port,'/api',b'{}')[0]==403
        page=None
        remote=[]
        if browser:
            context=browser.new_context(locale=locale,viewport={'width':320,'height':800})
            def restrict(route):
                if route.request.url.startswith(origin+'/'):
                    return route.continue_()
                remote.append(1)
                route.abort()
            context.route('**/*',restrict)
            page=context.new_page()
            page.set_default_timeout(130000)
            page.goto(url)
            page.locator('#verified[data-state="idle"]').wait_for()
            assert page.url==origin+'/'
        yield page,control
        if page:
            page.locator('#quit').click()
        else:
            control('quit')
        assert proc.wait(timeout=12)==0 and not remote
    finally:
        if context:
            context.close()
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=12)


def elapsed(start):
    return round(monotonic()-start,3)


def closed(port):
    with socket.socket() as check:
        assert check.connect_ex((HOST,port))!=0


def receive(run,root,port,route):
    with (forward(port) if route!='direct' else contextlib.nullcontext(port)) as endpoint:
        t=monotonic()
        status,challenge,raw=send(endpoint,'/proof/'+TX)
        assert status==200 and len(raw)==SIZE and replay.sha(raw)==HASH
        digest=replay.sha(challenge.encode()+raw).encode()
        assert send(endpoint,'/received',digest)[0]==204
        transfer=elapsed(t)
        if route=='direct':
            assert send(endpoint,'/received',digest)[0]==409
    # No packaged evidence in the disposable app. Recreate all 46 inputs only
    # from these received bytes and verify them under a fresh unprivileged profile.
    t=monotonic()
    evidence=root/(route+'.xz')
    evidence.write_bytes(lzma.compress(raw))
    app=run.parent/'app'
    assert not (app/'staging').exists()
    staging=replay.prepare(evidence,app)
    with opened(run,root/route) as (_,api):
        assert api('verify')['state']=='checking'
        while (v:=api())['state']=='checking':
            assert elapsed(t)<135
            sleep(.15)
        assert v['verified'] and v['sourceReads']==46 and not v['port'],v
    shutil.rmtree(staging)
    result=dict(route=route,bytes=len(raw),transfer_s=transfer,receiver_rebuild_and_verify_s=elapsed(t),
                native=True,ack=True)
    report['routes'].append(result)
    print(json.dumps(result),flush=True)


def receive_with_browser(page,run,root,port,route):
    # Sync Playwright dispatches the sender's intercepted requests only while
    # inside its API. Keep dispatching during native receiver work.
    with ThreadPoolExecutor(max_workers=1) as pool:
        job=pool.submit(receive,run,root,port,route)
        while not job.done():
            page.wait_for_timeout(100)
        job.result()


def observe(page,api,phase,predicate):
    start=monotonic()
    prior=None
    while True:
        s=api()
        ui=page.evaluate("""() => [
            document.querySelector('#verified').dataset.state,
            document.querySelector('#sharing').dataset.sharing,
            !document.querySelector('#result').hidden]""")
        current=(s['state'],s['sharing'],s['error'],s['verified'],bool(s['port']),ui)
        if current!=prior:
            print(json.dumps(dict(phase=phase,seconds=elapsed(start),service=current[:5],ui=ui)),flush=True)
            prior=current
        if s['state']=='error' or elapsed(start)>=130:
            raise AssertionError((phase,current))
        if predicate(s,ui):
            return
        page.wait_for_timeout(200)


def until(page,mode):
    page.locator('#sharing[data-sharing="'+mode+'"]').wait_for()


def consent(page,cap):
    page.locator('#preserve').click()
    assert page.locator('#start').is_disabled()
    assert not page.locator('#local').is_checked()
    page.locator('#local').check()
    page.locator('#limit').select_option(str(cap))
    page.locator('#consent').check()
    page.locator('#start').click()
    until(page,'serving')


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

def trial(installed,root,browser):
    state=root/'sender'
    t=monotonic()
    with opened(installed,state,browser) as (page,api):
        assert api()['sharing']=='off' and not api()['port']
        api('preserve',400,limitMiB=16,consent=False)
        api('preserve',400,limitMiB=16,consent=True)
        api('preserve',403,limitMiB=16,consent=True,local=True,external=True)
        api('retain',400,consent=False)
        assert not (state/'proofs').exists()
        report['open_s']=elapsed(t)
        start=monotonic()
        page.locator('#verify').press('Enter')
        observe(page,api,'verify',lambda s,u:s['verified'] and u[0]=='ready' and u[2])
        assert page.locator('#result').is_visible()
        report['one_action_s']=elapsed(start)
        report['launch_to_result_s']=elapsed(t)
        assert not (state/'proofs').exists()
        assert page.locator('#block').text_content()=='7' and page.locator('#tx').text_content()==TX
        assert api()['sourceReads']==46 and not api()['port']
        page.locator('#another').select_option('11')
        assert page.locator('#block').text_content()=='11' and '11 TEST' in page.locator('#event').text_content()
        page.locator('#another').select_option('7')
        page.locator('#fr').click()
        page.locator('html[lang="fr-CA"]').wait_for()
        assert page.evaluate('document.documentElement.scrollWidth<=320')
        start=monotonic()
        page.locator('#preserve').click()
        assert not page.locator('#local').is_checked() and page.locator('#budgetBox').is_hidden()
        page.locator('#consent').check()
        page.locator('#start').click()
        observe(page,api,'retain',lambda s,u:s['saved'] and s['sharing']==u[1]=='off' and not s['port'])
        report['retain_s']=elapsed(start)
        assert not api()['external'] and api()['objects']==46
        api('resume',409)
        start=monotonic()
        consent(page,16)
        report['preserve_s']=elapsed(start)
        v=api()
        assert v['objects']==46 and v['bytes']>=7249097 and v['deliveries']==0
        report['retained_file_bytes']=v['bytes']
        assert send(v['port'],'/proof/'+TX,headers={'Origin':'https://example.invalid'})[0]==403
        page.locator('#pause').click()
        until(page,'paused')
        closed(v['port'])
    print(json.dumps(report),flush=True)
    # Never mutate an installation or remove a real proof. Copy only software.
    path=root/'software'
    run=software(installed,path)
    receiver=root/'receiver'
    software(installed,receiver)
    assert not (receiver/'app/staging').exists()
    with opened(run,state,browser) as (page,api):
        assert api()['language']=='fr'
        until(page,'paused')
        assert not api()['port']
        start=monotonic()
        page.locator('#resume').click()
        until(page,'serving')
        report['restart_replay_s']=elapsed(start)
        assert api()['sourceReads']==0
        port=api()['port']
        receive_with_browser(page,receiver/'run',root,port,'direct')
        assert api()['deliveries']==1
        receive_with_browser(page,receiver/'run',root,port,'relay-a')
        observe(page,api,'quota',lambda s,u:s['sharing']==u[1]=='limit' and not s['port'])
        until(page,'limit')
        closed(port)
        assert api()['used']==2*SIZE and api()['deliveries']==2
        page.locator('#stop').click()
        until(page,'off')
    with opened(run,state,browser) as (page,api):
        until(page,'off')
        assert not api()['port'] and api()['used']==2*SIZE
        api('resume',409)
        consent(page,64)
        assert api()['sourceReads']==0
        port=api()['port']
        receive_with_browser(page,receiver/'run',root,port,'relay-b')
        assert api()['deliveries']==3 and api()['used']==3*SIZE
        page.locator('#stop').click()
        until(page,'off')
        closed(port)
    # Empty receiver, altered local input. No promotion or success state.
    shutil.copytree(installed.parent/'app/staging',path/'app/staging')
    next((path/'app/staging').iterdir()).write_bytes(b'corrupt')
    with opened(run,root/'bad',browser,'fr-CA') as (page,api):
        assert page.locator('html').get_attribute('lang')=='fr-CA'
        page.locator('#verify').click()
        page.locator('#verified[data-state="error"]').wait_for()
        assert not api()['verified'] and not api()['port'] and page.locator('#result').is_hidden()
    report.update(source_reads_after_restart=0,blocked_corruption=True,stop_survived_restart=True,
                  quota_closed=True,acknowledged=3,browser=browser.version)


if __name__=='__main__':
    replay.need(sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.getuid()!=0,
                'Use an unprivileged test account and python -I -B')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as folder,sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=sys.argv[2],headless=True)
        try:
            trial(Path(sys.argv[1]).resolve(),Path(folder).resolve(),browser)
        finally:
            browser.close()
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    report.update(child_cpu_s=round(usage.ru_utime+usage.ru_stime,3),max_child_rss_kib=usage.ru_maxrss)
    print('RESULT',json.dumps(report,sort_keys=True))
