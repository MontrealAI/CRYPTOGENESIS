"""Exercise a viewer-only correction on a copy of the pinned first build.
Only public proofs are read. All HTTP is intercepted. No signer or wallet needed.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import sys
import tempfile
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
envelope=runpy.run_path(str(APP/'projection.py'))['envelope']
patch=runpy.run_path(str(APP/'compat.py'))['patch']
receipt=runpy.run_path(str(HERE/'receipt.py'))['verify']


def require(ok,message):
    if not ok:
        raise ValueError(message)


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def prepare(build, web):
    record=build/'PASSAGE.json'
    require(sha(record)=='899fb42e1a740a412c0938d82744018b82825f7dda4cd760de44b6c22e8e4b9f',
            'Expected first linked build')
    src=build/'web'
    require(not any(x.is_symlink() for x in src.rglob('*')),'Unexpected link')
    shutil.copytree(src,web)
    files={str(x.relative_to(web)):sha(x) for x in web.rglob('*') if x.is_file()}
    require(files==json.loads(record.read_bytes())['files'],'Different browser bytes')
    patch(web)
    print('Base build',sha(record))
    print('Only watch.js changed',sha(web/'watch.js'),flush=True)


def closed(run,web,chromium,home):
    public=run/'public'
    rows=json.loads((public/'feed').read_bytes())['entries'][:2]
    room=json.loads((run/'routes.json').read_bytes())['body']['room']
    pin=sha(run/'trust.json')
    origin='https://localhost:8871'
    prefix='verified-prefix:'+room
    control={}
    refused=[]

    def serve(route):
        request=route.request
        url=urlsplit(request.url)
        path=url.path[1:] or 'index.html'
        headers={'Access-Control-Allow-Origin':origin,'Cache-Control':'no-store'}
        if (url.scheme!='https' or url.netloc not in ('localhost:8871','localhost:8872')
                or request.method!='GET' or '..' in path):
            refused.append(request.method)
            return route.abort()
        if path=='feed/'+room:
            return route.fulfill(body=json.dumps(control['feed']),content_type='application/json',
                                 headers=headers)
        if path in ('routes.json','trust.json'):
            file=run/path
        elif re.fullmatch('ipfs/bafkrei[a-z2-7]{52}',path):
            file=public/path[5:]
        elif re.fullmatch(r'(py/)?[a-zA-Z0-9._-]+',path):
            file=web/path
        else:
            refused.append('unexpected request')
            return route.abort()
        if not file.is_file() or file.is_symlink():
            refused.append('missing object')
            return route.abort()
        route.fulfill(path=file,headers=headers)

    def test(name,n,linked,expected,invalid_ids=False):
        feed=dict(entries=rows[:n],closed=True,online=0,pending=None,until=0,beat=0,renewal=None)
        control['feed']=envelope(feed) if linked else feed
        if invalid_ids:
            control['feed']['entries'][0]['ids']=['0'*64]
        if page.url=='about:blank':
            page.goto(f'{origin}/?fr&net={pin}#room/{room}')
        else:
            page.reload()
        if expected:
            page.wait_for_function("""n=>document.querySelector('#height').textContent==='#'+n&&
                document.querySelector('#status').textContent==='Finalité suspendue'""",arg=n)
        else:
            page.wait_for_function("""()=>document.querySelector('#info').textContent.startsWith(
                'Impossible de vérifier le flux')""")
            require(page.locator('#height').inner_text()=='—','Displayed an unchecked block')
        require(page.locator('#join').get_attribute('href') is None,'Unexpected Join')
        saved=page.evaluate('key=>JSON.parse(localStorage.getItem(key))',prefix)
        if expected:
            require(saved['height']==n and saved['cid']==rows[n-1]['chunk' if linked else 'cid']
                    and bool(saved.get('linked'))==linked,'Different viewer anchor')
        else:
            require(saved==prior,'Anchor regressed')
        print(name,'verified' if expected else 'refused','floor',saved['height'],'Join disabled',
              flush=True)
        return saved

    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chromium,env=dict(os.environ,HOME=str(home)),
            args=['--disable-gpu','--no-proxy-server','--disable-background-networking',
                  '--host-resolver-rules=MAP * ~NOTFOUND'])
        try:
            ctx=browser.new_context(viewport={'width':390,'height':800},service_workers='block')
            ctx.route('**/*',serve)
            page=ctx.new_page()
            page.set_default_timeout(65000)
            print('Closed feed controls on public prefixes. HTTP intercepted.')
            test('v1',1,False,True)
            prior=test('v1 to linked',2,True,True)
            test('rollback',1,True,False)
            test('wrong transaction list',2,True,False,invalid_ids=True)
            require(test('intact retry',2,True,True)==prior,'Recovery changed the anchor')
            test('format downgrade',2,False,False)
            require(not refused,'Unexpected requests')
        finally:
            browser.close()


def main(run,build,chromium):
    with tempfile.TemporaryDirectory() as scratch:
        root=Path(scratch)
        web=root/'web'
        prepare(build,web)
        closed(run,web,chromium,root)
        receipt(run,web,chromium)


if __name__=='__main__':
    main(*(Path(x).resolve(strict=True) for x in sys.argv[1:]))
