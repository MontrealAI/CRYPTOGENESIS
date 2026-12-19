"""Check the packed role twice in an empty, private home. No production files."""
import json, os, secrets, shutil
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

kit, chrome = map(Path,sys.argv[1:])
assert __debug__
with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
    root=Path(temp)
    store=root/'.local/share/sovereign-test-app-218'
    challenge=secrets.token_hex(16)
    copied=root/'installed'
    shutil.copytree(kit,copied)
    kit=copied
    browser=pw.chromium.launch(executable_path=chrome)
    for i in range(3):
        home=root/('first' if i==0 else 'second')
        home.mkdir(exist_ok=True)
        store=home/'.local/share/sovereign-test-app-218'
        proc=subprocess.Popen(['node','node.mjs','--test-pipe'],cwd=kit,env=dict(os.environ,HOME=str(home)),
                              stdout=subprocess.PIPE,text=True)
        try:
            launch=proc.stdout.readline().strip()
            assert launch.startswith('http://127.0.0.1:')
            origin=launch.split('#')[0]
            context=browser.new_context(locale='fr-CA' if i else 'en-CA',service_workers='block',
                                        viewport=dict(width=360,height=820))
            page=context.new_page()
            bad=[]
            page.on('pageerror',lambda exc:bad.append(str(exc)))
            page.on('request',lambda req:bad.append('outside') if urlsplit(req.url).hostname!='127.0.0.1' else None)
            page.goto(launch)
            page.click('#preserve')
            page.wait_for_selector('#keep:enabled')
            assert '#' not in page.url and page.is_hidden('#local')
            assert context.request.post(origin+'serve').status==403
            assert store.exists()==(i==2)
            assert page.inner_text('#keep')==['Save on this device','Enregistrer sur cet appareil','Vérifier et réparer'][i]
            page.click('#keep')
            page.wait_for_selector('#local:visible',timeout=60000)
            assert page.is_hidden('#visit') and store.exists()
            page.reload()
            page.click('#preserve')
            page.wait_for_selector('#local:visible')
            page.click('#local')
            page.wait_for_selector('#visit:visible')
            link=page.get_attribute('#visit','href')
            assert link.startswith('http://127.0.0.1:') and not link.startswith(origin)
            with context.expect_page() as opened:
                page.click('#visit')
            copy=opened.value
            copy.wait_for_selector('a[href="reader.html"]')
            copy.close()
            page.click('#verify')
            page.wait_for_selector('#outcome')
            assert page.text_content('#block')=='7'
            assert page.inner_text('[data-desktop=off]')==('Local seulement' if i else 'Local only')
            assert '10 min' in page.inner_text('[data-desktop=quit]')
            await_text=page.inner_text('[data-desktop=traffic]')
            page.set_input_files('#file',dict(name='damaged.json',mimeType='application/json',buffer=b'{}'))
            page.wait_for_selector('#error:not(:empty)')
            assert page.inner_text('[data-desktop=traffic]')==await_text
            page.click('#local')
            page.wait_for_selector('#visit',state='hidden')
            import socket
            with socket.socket() as s:
                assert s.connect_ex(('127.0.0.1',urlsplit(link).port))!=0
            page.click('#finish')
            assert proc.wait(timeout=15)==0
            assert not bad,bad
            if i==1:
                (kit/'app.car').unlink()
            result=json.loads(subprocess.check_output(['node','cold.mjs',challenge],cwd=kit,env=dict(os.environ,HOME=str(home))))
            assert (result['files'],result['blocks'])==(52,170)
            if i: assert result==prior
            prior=result
            (root/str(i)).write_text(json.dumps(result))
            print('PASS',i,browser.version,'cold',result['blocks'],flush=True)
            context.close()
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=15)
    browser.close()
    script=Path(__file__).with_name('compare.py')
    args=[sys.executable,'-I','-B',script,Path(sys.argv[1])/'app.car',challenge,root/'0',root/'1']
    subprocess.run(args,check=True)
    args[5]=secrets.token_hex(16)
    assert subprocess.run(args,stderr=subprocess.DEVNULL).returncode!=0
    block=next((store/'blocks').rglob('*.data'))
    block.unlink()
    assert subprocess.run(['node','cold.mjs',challenge],cwd=kit,env=dict(os.environ,HOME=str(home)),
                          stderr=subprocess.DEVNULL).returncode!=0
    print('PASS missing block refused')
