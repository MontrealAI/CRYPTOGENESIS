"""No signing. Exercise the page with retained public evidence and invalid input."""
import sys, subprocess, hashlib, json
from pathlib import Path
from contextlib import ExitStack
from playwright.sync_api import sync_playwright
folder=Path(sys.argv[1])
src=folder/'restore.json'
pin=hashlib.sha256(src.read_bytes()).hexdigest()
anchor=subprocess.check_output([sys.executable,'-ISB','anchor.py',src],text=True).strip()
with ExitStack() as stack:
    proc=subprocess.Popen([sys.executable,'-ISB','portable/serve.py'],stdout=subprocess.PIPE,text=True)
    stack.callback(proc.wait);stack.callback(proc.terminate)
    url=proc.stdout.readline().strip()
    pw=stack.enter_context(sync_playwright())
    b=pw.chromium.launch(executable_path='/tmp/chromium',args=['--disable-gpu','--disable-background-networking'])
    stack.callback(b.close)
    for case in ('transfer','anchor','receipt','code'):
        p=b.new_page(service_workers='block')
        p.set_default_timeout(90000)
        p.goto(url)
        data=src.read_bytes()
        if case=='receipt':
            x=json.loads(data)
            x['check']['signed']=2
            data=json.dumps(x,sort_keys=True,separators=(',',':')).encode()
        p.set_input_files('#original',dict(name='restore.json',mimeType='application/json',buffer=data))
        p.fill('#pin','0'*64 if case=='transfer' else hashlib.sha256(data).hexdigest())
        p.fill('#anchor','0'*64 if case=='anchor' else anchor)
        p.click('#open')
        if case=='code':
            p.wait_for_selector('#secret')
            p.fill('#secret','0'*64)
            p.click('#unlock')
        p.wait_for_function("()=>document.querySelector('output').textContent.startsWith('Stopped')")
        if p.is_visible('#pay') or p.is_visible('#verify'): raise ValueError(case)
        print('refused',case,flush=True)
        p.context.close()
