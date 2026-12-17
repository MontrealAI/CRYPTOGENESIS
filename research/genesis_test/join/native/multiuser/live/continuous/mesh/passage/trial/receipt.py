"""Public-only, read-only receipt UI regression. No listener or live gateway."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify(run, web, chromium):
    public=run/'public'
    entries=json.loads((public/'feed').read_bytes())['entries']
    grant=entries[1]
    tx,=grant['ids']
    require(grant['height']==2 and tx!='0'*64, 'Expected the original block 2 grant')
    room=json.loads((run/'routes.json').read_bytes())['body']['room']
    pin=digest((run/'trust.json').read_bytes())
    checks=Counter()

    def serve(route):
        # Fulfil every request in the test process. No fallback to a network.
        request=route.request
        url=urlsplit(request.url)
        name=url.path[1:] or 'index.html'
        checks[request.method]+=1
        if (url.scheme!='https' or url.netloc not in ('localhost:8871','localhost:8872') or
                request.method!='GET' or '..' in name):
            checks['refused']+=1
            return route.abort()
        if name in ('trust.json','routes.json'):
            path=run/name
        elif re.fullmatch('ipfs/bafkrei[a-z2-7]{52}',name):
            path=public/name[5:]
            checks['proofs']+=1
        elif re.fullmatch(r'(py/)?[a-zA-Z0-9._-]+',name):
            path=web/name
        else:
            checks['refused']+=1
            return route.abort()
        if not path.is_file() or path.is_symlink():
            checks['refused']+=1
            return route.abort()
        route.fulfill(path=path,headers={'Access-Control-Allow-Origin':'https://localhost:8871',
                                         'Cache-Control':'no-store'})

    def visit(browser, version, language, valid):
        root=grant['cid' if version=='v1' else 'chunk']
        width=390 if language=='fr' else 1100
        ctx=browser.new_context(viewport={'width':width,'height':800},service_workers='block')
        ctx.route('**/*',serve)
        page=ctx.new_page()
        page.set_default_timeout(65000)
        before=checks['proofs']
        try:
            selected=tx if valid else '0'*64
            page.goto(f'https://localhost:8871/?{language}&net={pin}#receipt/{room}/{root}/{selected}')
            page.wait_for_function("""()=>!document.querySelector('#proof').hidden||
                ['Unable to verify','Vérification impossible'].includes(
                document.querySelector('#latest').textContent)""")
            require(page.locator('#join').get_attribute('href') is None, 'No historical Join')
            require(page.locator('#proof').is_hidden()!=valid, 'Unexpected verification result')
            require(page.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'Width')
            require(checks['proofs']-before>=8, 'Refused before reading history')
            if valid:
                expected='Historique vérifié' if language=='fr' else 'Verified history'
                require(page.locator('#status').inner_text()==expected, 'Live label on history')
                require(page.locator('#height').inner_text()=='#2', 'Wrong height')
                require(tx in page.locator('#proof').inner_text(), 'Wrong ID')
                require('100 TEST' in page.locator('#latest').inner_text(), 'Wrong amount')
                require(page.locator('#download').count()==int(version=='v1'), 'Wrong file format')
                rows=page.locator('#events .row')
                require(rows.count()==2 and rows.first.get_attribute('href').endswith(
                    f'#receipt/{room}/{root}/{tx}'), 'Wrong receipt link')
            else:
                require(page.locator('#events .row').count()==0, 'Unverified timeline')
            print(version,language,width,'block 2 verified' if valid else 'unknown transaction refused',
                  checks['proofs']-before,'proof reads',flush=True)
        finally:
            ctx.close()

    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        env=dict(os.environ,HOME=tmp)
        browser=pw.chromium.launch(executable_path=chromium,env=env,args=[
            '--disable-gpu','--no-proxy-server','--disable-background-networking',
            '--host-resolver-rules=MAP * ~NOTFOUND'])
        try:
            print('Private offline Chromium',browser.version,'on one host. Requests intercepted.')
            print('watch.js',digest((web/'watch.js').read_bytes()))
            print('Room',room)
            print('Grant',tx)
            print('v1',grant['cid'])
            print('v2',grant['chunk'])
            for version in ('v1','v2'):
                for lang in ('en','fr'):
                    visit(browser,version,lang,True)
                visit(browser,version,'fr',False)
        finally:
            browser.close()
    require(not checks['refused'] and not checks['POST'], 'Unexpected path')
    print('Six fresh contexts. Zero feed reads, submissions or requests outside the fixture.')


if __name__=='__main__':
    verify(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
