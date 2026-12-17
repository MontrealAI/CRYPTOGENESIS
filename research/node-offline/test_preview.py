"""Exercise one actual download in temporary homes. Use loopback only."""
from pathlib import Path
import json
import os
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from playwright.sync_api import sync_playwright,expect

def check(kit,home,archive=None):
    height=516 if archive else 11
    count=2066 if archive else 46
    cmd=[sys.executable,'-I','-B',str(kit)]
    if archive:
        cmd+=['--archive',str(archive)]
    root=home/('SOVEREIGN-Offline-u1-h'+str(height))
    env=dict(os.environ,HOME=str(home))
    before=home/'mesh1'
    before.mkdir(exist_ok=True)
    sentinel=before/'untouched'
    sentinel.write_bytes(b'original')
    url=root/'dashboard.url'
    with subprocess.Popen(cmd,env=env,stdout=subprocess.DEVNULL) as p:
        try:
            for _ in range(900):
                if url.exists():
                    break
                assert p.poll() is None
                time.sleep(.1)
            assert not url.stat().st_mode&0o077
            address=url.read_text().strip()
            origin,key=address.split('/#')
            assert origin.startswith('http://127.0.0.1:') and key
            def state():
                with urlopen(Request(origin+'/state',headers={'X-Local-Control':key}),timeout=8) as res:
                    return json.load(res)
            assert not state()['authorized']
            bad=dict(state()['settings'],enabled=True)
            try:
                urlopen(Request(origin+'/state',json.dumps(bad).encode(),headers={
                    'X-Local-Control':key,'Content-Type':'application/json','Origin':origin}),timeout=8)
            except HTTPError as err:
                assert err.code==409
            else:
                raise AssertionError('Must refuse sharing')
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=shutil.which('google-chrome') or shutil.which('chromium'),
                                           args=['--disable-background-networking','--no-first-run'])
                for width,lang,title in [(1280,'en-CA','Help preserve the network'),(375,'fr-CA','Aider à préserver le réseau')]:
                    page=browser.new_page(locale=lang,viewport={'width':width,'height':860})
                    errors=[]
                    page.on('pageerror',lambda e: errors.append(str(e)))
                    page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
                    page.goto(address)
                    expect(page.locator('h1')).to_have_text(title)
                    expect(page.locator('#start')).to_be_disabled()
                    expect(page.locator('#stop')).to_be_disabled()
                    expected=str(height)+(' blocks verified' if width==1280 else ' blocs vérifiés')
                    expect(page.locator('#replay')).to_have_text(expected,timeout=360000)
                    assert page.url==origin+'/' and not errors
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    assert page.locator('#cid').text_content()==state()['archive']['receipt']
                    page.locator('#lang').click()
                    if width==375:
                        page.locator('#traffic').fill('850')
                        page.locator('#draft').click()
                        expect(page.locator('#error')).to_have_text('Saved locally. Sharing stays off.')
                    assert not errors
                    print('PASS',lang,width,browser.version,expected,flush=True)
                    page.close()
                browser.close()
            s=state()
            assert not s['authorized'] and not s['settings']['enabled'] and not s['status']['serving']
            assert s['archive']['objects']==count and s['archive']['peerReads']==0
        finally:
            if p.poll() is None:
                p.send_signal(signal.SIGINT)
            p.wait(timeout=20)
    assert not url.exists() and not (root/'transport.key').exists() and sentinel.read_bytes()==b'original'
    subprocess.run(cmd+['--audit'],check=True,env=env,timeout=360)
    data=json.loads((root/'last-success.json').read_bytes())
    assert data['reopened'] and data['sourceReads']==0 and data['height']==height and data['objects']==count
    assert not data['sharing'] and not data['writes'] and data['current_balance'] is None
    bad=home/'bad.zip'
    bad.write_bytes(b'invalid')
    res=subprocess.run(cmd[:4]+['--archive',bad,'--audit'],env=env,stderr=subprocess.PIPE,timeout=60)
    assert res.returncode!=0 and b'Wrong 516-block archive' in res.stderr
    print('PASS cold replay, hash refusal, disabled sharing and isolated state')

if __name__=='__main__':
    assert __debug__
    with TemporaryDirectory() as folder:
        check(Path(sys.argv[1]).resolve(),Path(folder),Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None)
