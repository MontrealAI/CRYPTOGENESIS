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

def serve(stack):
    s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Static,directory="web"))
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
    first,second=serve(stack),serve(stack)
    pw=stack.enter_context(sync_playwright())
    def start(origin):
        b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--disable-gpu'])
        page=b.new_page()
        page.on('console',lambda m:print(m.text[:240],flush=True))
        page.on('pageerror',lambda m:print(str(m)[:900],flush=True))
        page.goto(base+str(origin.server_port)+'/')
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
    client,y=start(second)
    y.evaluate("""args=>{newcomer(...args).then(v=>window.done=v).catch(e=>window.failed=String(e))}""",[base+str(ports[1]),pins])
    for i in range(650):
        err=x.evaluate("window.failed") or y.evaluate("window.failed")
        require(not err,err)
        if x.evaluate("!!window.completed") and y.evaluate("!!window.done"):
            break
        time.sleep(.5)
    report=y.evaluate("window.done")
    save("newcomer.json",report)
    require(report['result']['balance']==84,'Wrong settlement')
    data=x.evaluate('window.completed')
    save("browser.json",data)
    client.close()
    b.close()
    print("All browser processes closed",flush=True)
    endpins=pack(data['history'],dirs[1:])
    cold,z=start(second)
    recovery=z.evaluate("args=>recover(role(),...args)",[base+str(ports[1]),endpins])
    require(recovery["rows"][-1]["settlements"]==[report["result"]["settlement"]],"Receipt mismatch")
    save("cold.json",recovery)
    print('Complete',round(time.monotonic()-t,2),cold.version,flush=True)
    cold.close()
