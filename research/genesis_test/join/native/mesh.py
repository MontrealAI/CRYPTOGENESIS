"""One machine only. Driver controls outages and copies public CARs, never signs or orders."""
import os, time, sys, json, subprocess, threading, http.server, functools, shutil, tempfile
from contextlib import ExitStack
from pathlib import Path
from playwright.sync_api import sync_playwright
from client import Static
PARENT = Path('..')
out=Path(sys.argv[1])
out.mkdir()
base="http://127.0.0.1:"
ports=[18963,18964]

def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def wait(test):
    for _ in range(450):
        if test():
            return
        time.sleep(.1)
    raise TimeoutError()

def serve(stack,directory='web'):
    s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Static,directory=str(directory)))
    threading.Thread(target=s.serve_forever,daemon=True).start()
    stack.callback(s.server_close)
    stack.callback(s.shutdown)
    return s

def stop(p):
    if p.poll() is None:
        p.terminate()
        p.wait(timeout=10)

def save(name,value):
    (out/name).write_text(json.dumps(value))

def pack(h,providers):
    name="h"+str(len(h["seals"]))
    save(name+".json",h)
    car=out/(name+".car")
    pins=json.loads(subprocess.check_output(["node","pack.mjs",out/(name+".json"),car]))
    save(name+"-pins.json",pins)
    for directory in providers:
        tmp=directory/'import.tmp'
        shutil.copyfile(car,tmp)
        tmp.rename(directory/car.name)
        wait(lambda:(directory/(car.name+'.saved')).exists())
    return pins

with ExitStack() as stack:
    root=Path(stack.enter_context(tempfile.TemporaryDirectory()))
    dirs=[root/i for i in ['A','B']]
    providers=[]
    for d,port in zip(dirs,ports):
        d.mkdir()
        log=out/(d.name+'.log')
        p=subprocess.Popen(['node','provider.mjs','serve',d,str(port)],cwd=PARENT,
            stdout=stack.enter_context(log.open('w')),stderr=subprocess.STDOUT)
        providers.append(p)
        stack.callback(stop,p)
        wait(lambda:'"ready":true' in log.read_text() or p.poll()!=None)
        require(p.poll() is None,'Provider unavailable')
    entry=shutil.copytree('web',root/'entry')
    first,second=serve(stack),serve(stack,entry)
    pw=stack.enter_context(sync_playwright())
    def start(origin):
        b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--disable-gpu'])
        page=b.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        page.set_default_timeout(95000)
        page.on('console',lambda m:print(m.text[:240],flush=True))
        page.on('pageerror',lambda m:print(str(m)[:900],flush=True))
        page.goto(base+str(origin.server_port)+('/operators.html' if origin==first else '/'))
        return b,page
    b,x=start(first)
    t=time.monotonic()
    x.evaluate("""links=>{lab(console.log,links).then(v=>window.completed=v).catch(e=>window.failed=String(e))}""",
        ["ws://127.0.0.1:"+str(port)+"/mesh" for port in ports])
    x.wait_for_function('window.cut || window.failed', timeout=360000)
    require(not x.evaluate('window.failed'),x.evaluate('window.failed'))
    pins=pack(x.evaluate('window.cut'),dirs)
    stop(providers[0])
    first.shutdown()
    first.server_close()
    print("Stopped first origin, first relay and first store",flush=True)
    x.evaluate("window.resume()")
    x.wait_for_function("window.listening || window.failed")
    # Only a static operator fixture supplies the pre-loss trust pins.
    session=dict(format="join-native-session-1",provider=base+str(ports[1]),pins=pins)
    (entry/'session.json').write_text(json.dumps(session))
    client,y=start(second)
    y.context.grant_permissions(['clipboard-read','clipboard-write'],origin=base+str(second.server_port))
    def shot(page,label):
        page.screenshot(path=out/(label+'.png'))
        require(page.evaluate('document.body.scrollWidth<=innerWidth'),'horizontal overflow')
    def wait_page(page,target):
        for _ in range(960):
            err=x.evaluate('window.failed')
            require(not err,err)
            if page.evaluate(target):
                return
            if page.locator('#retry').is_visible():
                shot(page,'failure')
                raise ValueError(page.locator('#message').inner_text())
            time.sleep(.125)
        raise TimeoutError(target)
    shot(y,'get')
    opened=time.monotonic()
    y.locator('#get').click()
    wait_page(y,"!document.querySelector('#form').hidden")
    funded=time.monotonic()
    require(y.locator('#funds').inner_text()=='100 TEST','Wrong initial balance')
    shot(y,'send')
    for value in ('0','92','-1','0.1','1e2',''):
        y.locator('#amount').fill(value)
        require(y.locator('#send').is_disabled(),'Invalid amount accepted')
    y.locator('#to').select_option('bob')
    y.locator('#amount').fill('11')
    shot(y,'chosen')
    sent=time.monotonic()
    y.locator('#send').click()
    wait_page(y,"document.querySelector('#outcome').innerText==='Pending'")
    waiturl=y.url
    shot(y,'pending')
    require(y.locator('#copy').is_hidden() and y.locator('#verify').is_hidden(),'Early finality controls')
    wait_page(y,"document.querySelector('#outcome').innerText==='Finalized'")
    final=time.monotonic()
    shot(y,'final')
    require(y.locator('#copy').is_visible() and y.locator('#verify').is_visible(),'Missing receipt controls')
    x.wait_for_function('window.completed || window.failed')
    data=x.evaluate('window.completed')
    save('browser.json',data)
    require(len(data['history']['seals'])==5,'Unexpected height')
    endpins=pack(data['history'],dirs[1:])
    session['latest']=endpins['cid']
    (entry/'session.json').write_text(json.dumps(session))
    y.locator('#verify').click()
    wait_page(y,"!document.querySelector('#proof').hidden")
    verified=time.monotonic()
    shot(y,'checked')
    y.locator('#copy').click()
    y.wait_for_function("document.querySelector('#message').textContent==='Link copied'")
    link=y.evaluate('navigator.clipboard.readText()')
    require(link==y.url and '#receipt/'+endpins['cid']+'/' in link,'Wrong link')
    require(waiturl.split('/')[-1]==link.split('/')[-1],'Identity changed')
    certified=y.locator('#identity').inner_text()
    client.close()
    b.close()
    print("All validating and sender browsers closed",flush=True)
    cold,z=start(second)
    read=time.monotonic()
    z.goto(link)
    z.wait_for_function("!document.querySelector('#proof').hidden")
    replayed=time.monotonic()
    require(z.locator('#identity').inner_text()==certified,'Wrong receipt')
    require(z.locator('#sum').inner_text()=='11 TEST' and 'bob' in z.locator('#who').inner_text(),'Wrong terms')
    shot(z,'recipient')
    z.set_viewport_size({"width":320,"height":640})
    z.locator('#lang').click()
    shot(z,'recipient-fr')
    require(z.locator('#outcome').inner_text()=='Finalisé','Translation')
    z.goto(link[:-1]+('1' if link[-1]=='0' else '0'))
    z.wait_for_function("document.querySelector('#outcome').innerText==='Receipt unavailable'")
    require(z.locator('#copy').is_hidden(),'Altered receipt accepted')
    z.goto(waiturl)
    z.wait_for_function("!document.querySelector('#proof').hidden")
    require(z.locator('#identity').inner_text()==certified,'Wrong resumed receipt')
    report=dict(chromium=cold.version,registration_ms=round((funded-opened)*1000),
        payment_ms=round((final-sent)*1000),recipient_ms=round((replayed-read)*1000),
        amount=11,recipient='bob',invalid_amounts_refused=6,altered_id_refused=True,
        pending_link_recovered=True,closed_before_receipt=True,
        origin_stopped=True,physical=False,uncoached=False)
    save("phone.json",report)
    print(report,flush=True)
    cold.close()
