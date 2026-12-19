import secrets,pexpect,subprocess,sys,hashlib,re,json,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
from contextlib import ExitStack
secret=secrets.token_hex(32)
dst=Path(sys.argv[1])
other=dst.with_name(dst.name+'-second')
other.mkdir()
browser='/tmp/chromium'
pin='121099f04533e9a85d94d53e8c6f2c4257cddfd2765969e76263be48f21f3b45'
with ExitStack() as stack:
    a=pexpect.spawn(sys.executable,['-uIB','first.py',str(dst),pin,browser,'candidate'],encoding='utf8',timeout=180,echo=False)
    stack.callback(a.close,force=True)
    def wait(s):
        try:a.expect_exact(s)
        except Exception:
            print(a.before.replace(secret,'[private]')[-400:])
            raise RuntimeError('controller stopped') from None
    wait('bytes in hex: ');a.sendline(secret)
    def receive(name):
        wait('Transfer '+name+'.json ')
        pin=a.readline().strip()
        f=dst/(name+'.json')
        assert hashlib.sha256(f.read_bytes()).hexdigest()==pin
        shutil.copy(f,other)
        return pin
    first=receive('restore')
    print('h3 received',flush=True)
    server=subprocess.Popen([sys.executable,'-ISB','portable/serve.py'],stdout=subprocess.PIPE,text=True)
    stack.callback(server.wait);stack.callback(server.terminate)
    origin=server.stdout.readline().strip()
    pw=stack.enter_context(sync_playwright())
    b=pw.chromium.launch(executable_path=browser,args=['--disable-gpu','--disable-background-networking'])
    stack.callback(b.close)
    p=b.new_page(accept_downloads=True,service_workers='block')
    p.set_default_timeout(120000)
    p.on('console',lambda m:print(m.type,m.text[:140].replace(secret,'***'),flush=True) if m.type=='error' else None)
    p.goto(origin)
    def run(button):
        p.click('#'+button)
        p.wait_for_function("()=>!document.querySelector('output').textContent.includes('Checking')")
        status=p.inner_text('output')
        print(status,flush=True)
        assert 'Stopped' not in status
    p.set_input_files('#original',other/'restore.json');p.fill('#pin',first);p.fill('#anchor',subprocess.check_output([sys.executable,'-ISB','anchor.py',dst/'restore.json'],text=True).strip());run('open')
    p.fill('#secret',secret);run('unlock')
    def send(button,name):
        with p.expect_download() as evt:run(button)
        f=other/(name+'.json')
        evt.value.save_as(f)
        data=f.read_bytes()
        digest=hashlib.sha256(data).hexdigest()
        assert digest in p.inner_text('#records') and secret.encode() not in data
        wait('Independent SHA256 for '+name+': ')
        shutil.copy(f,dst)
        a.sendline(digest)
    send('pay','payment')
    last=receive('final')
    p.set_input_files('#result',other/'final.json');p.fill('#endpin',last)
    send('verify','verified')
    wait('PASS ');print(a.readline())
