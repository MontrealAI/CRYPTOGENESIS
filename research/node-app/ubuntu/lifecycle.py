"""Exercise the real deb in a private empty dpkg database. No host installation."""
from pathlib import Path
import os,sys,tempfile,subprocess,tarfile,shutil
from playwright.sync_api import sync_playwright

old,new,chrome=map(Path,sys.argv[1:])
assert __debug__ and os.getuid()!=0
name='sovereign-node-test-preserve'
def run(*cmd,**kw):
    subprocess.run(cmd,check=True,**kw)
with tempfile.TemporaryDirectory() as scratch, sync_playwright() as pw:
    base=Path(scratch)
    root=base/'root'
    db=root/'var/lib/dpkg'
    for n in ['updates','info','parts','triggers']:(db/n).mkdir(parents=True)
    (db/'status').write_text('')
    home=base/'user'
    home.mkdir()
    sentinel=home/'existing-node'
    sentinel.write_bytes(b'untouched')
    dpkg=['dpkg',f'--root={root}',f'--log={base}/dpkg.log','--force-not-root','--force-depends']
    kit=root/'usr/lib'/name
    store=home/'.local/share/sovereign-test-app-218'
    browser=pw.chromium.launch(executable_path=chrome)
    for i,package in enumerate([old,new]):
        print('Install',package.name,flush=True)
        with subprocess.Popen(['dpkg-deb','--fsys-tarfile',package],stdout=subprocess.PIPE) as reader:
            with tarfile.open(fileobj=reader.stdout,mode='r|') as tar,(db/'statoverride').open('w') as out:
                for m in tar:
                    p=root/m.name
                    assert p.is_relative_to(root) and '..' not in p.parts
                    assert (m.isfile() or m.isdir()) and m.uid==m.gid==0
                    if p!=root:out.write(f'#{os.getuid()} #{os.getgid()} {m.mode:o} /{p.relative_to(root)}\n')
            reader.stdout.read()
            assert reader.wait()==0
        run(*dpkg,'--install',package)
        run('desktop-file-validate',root/f'usr/share/applications/{name}.desktop')
        run('sha256sum','--quiet','-c','SHA256SUMS',cwd=kit)
        proc=subprocess.Popen([kit/'node','node.mjs','--test-pipe'],cwd=kit,env=dict(os.environ,HOME=str(home)),
                              stdout=subprocess.PIPE,text=True)
        try:
            url=proc.stdout.readline().strip()
            assert url.startswith('http://127.0.0.1:')
            context=browser.new_context(locale=['en-CA','fr-CA'][i],service_workers='block')
            p=context.new_page()
            bad=[]
            def route(r):
                if r.request.url.startswith('http://127.0.0.1:'):r.continue_()
                else:bad.append('external request');r.abort()
            context.route('**/*',route)
            p.on('pageerror',lambda e:bad.append(str(e)))
            p.goto(url)
            p.click('#preserve')
            p.wait_for_selector('#keep:enabled')
            assert p.is_hidden('#visit') and p.is_hidden('#local') and store.exists()==bool(i)
            p.click('#keep')
            p.wait_for_selector('#local:visible',timeout=120000)
            assert p.is_hidden('#visit')
            p.click('#local')
            p.wait_for_selector('#visit:visible')
            p.click('#verify')
            p.wait_for_selector('#outcome',timeout=180000)
            assert p.inner_text('#block')=='7' and p.inner_text('[data-desktop=off]')==['Local only','Local seulement'][i]
            assert p.locator('[data-i=checked]').inner_text().find(['Native replay','réexécution native'][i])>=0
            print('PASS native',browser.version,i,flush=True)
            p.click('#local')
            p.wait_for_selector('#visit',state='hidden')
            p.click('#finish')
            assert proc.wait(timeout=15)==0 and not bad
            context.close()
        finally:
            if proc.poll()==None:proc.terminate();proc.wait(timeout=15)
        if i==0:
            next((store/'blocks').rglob('*.data')).unlink()
        else:
            run(kit/'node','cold.mjs',os.urandom(16).hex(),cwd=kit,env=dict(os.environ,HOME=str(home)))
    browser.close()
    run(*dpkg,'--purge',name)
    assert not kit.exists() and (store/'app.db').is_file() and sentinel.read_bytes()==b'untouched'
    print('PASS upgrade, repair, stop, purge and data preservation')
