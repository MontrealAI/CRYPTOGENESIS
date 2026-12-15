"""Two isolated WebKit browser processes on one Linux host. No field independence."""
import json,sys,time,tempfile,subprocess,http.server,threading,functools
from pathlib import Path
from contextlib import ExitStack
from playwright.sync_api import sync_playwright
from client import Static
from loopback_stun import sock

source=Path(sys.argv[1])
pins=json.loads((source/'first.json').read_bytes())
last=json.loads((source/'last.json').read_bytes())
history=json.loads((source/'browser.json').read_bytes())
def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        proc.wait(timeout=8)
def check(condition):
    if not condition:
        raise ValueError("Missing direct or recovery evidence")

with ExitStack() as stack:
    temp=Path(stack.enter_context(tempfile.TemporaryDirectory()))
    providers=[]
    paths=[]
    for i in range(2):
        port=19007+i
        paths.append('http://127.0.0.1:'+str(port))
        proc=subprocess.Popen(['node','relay.mjs',str(temp/str(i)),str(port)],stdout=subprocess.PIPE,text=True)
        providers.append(proc)
        stack.callback(stop,proc)
        check('ready' in proc.stdout.readline())
    server=stack.enter_context(http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Static,directory='web')))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    stack.callback(server.shutdown)
    pw=stack.enter_context(sync_playwright())
    def start(direct):
        browser=pw.webkit.launch()
        page=browser.new_page()
        page.goto('http://127.0.0.1:%s/'%server.server_port)
        if direct:
            page.evaluate("cfg=>enablePeers(cfg,'observer')",dict(direct=True,chain=pins['chain'],relays=paths[:1],
                ice=['stun:127.0.0.1:'+str(sock.getsockname()[1])]))
        return browser,page
    left,a=start(True)
    right,b=start(True)
    def report():
        return b.evaluate("directPeer.report()")
    for i in range(100):
        if report()['selected']:break
        time.sleep(.25)
    before=report()
    print('selected',before,flush=True)
    check(before['selected'] and before['selected'][0]['path']=='direct')
    root=a.evaluate("""async ([data,locations])=>{
      const w=role()
      try{
        await w('inspect',JSON.stringify(data))
        const {seals,checkpoints,receipts,...profile}=data
        return await pinHistory(locations,{profile,seals,checkpoints,receipts})
      }finally{w.close()}
    }""",[history,paths])
    check(root['copies']==2 and root['cid']==last['cid'])
    def fetch(page,path):
        return page.evaluate("""async ([base,cid,pins,id])=>{
          const t=performance.now(), proof=await fetchParts(base,cid)
          const w=role()
          try{
            const r=await w('receipt',proof.parts,pins,id)
            return {txid:r.id,settlement:r.settlement,ipfs:proof.bytes,ms:Math.round(performance.now()-t)}
          }finally{w.close()}
        }""",[path,root['cid'],pins,last['ids'][0]])
    first=fetch(b,paths[0])
    check(first['ipfs']==0)
    stop(providers[0])
    for x in (a,b):
        x.evaluate('directPeer.signal.close()')
    previous=report()
    second=fetch(b,paths[0])
    after=report()
    check(second['ipfs']==0 and after['chunkRx']>previous['chunkRx'])
    check(after['selected'][0]['path']=='direct' and after['selected'][0]['received']>previous['selected'][0]['received'])
    check(after['signalRx']==previous['signalRx'] and after['signalTx']==previous['signalTx'])
    left.close()
    right.close()
    fresh,c=start(False)
    third=fetch(c,paths[1])
    check(third['ipfs']>0 and first['settlement']==second['settlement']==third['settlement'])
    result=dict(engine=fresh.version,root=root,initial=first,isolated=second,cold=third,
        before=before,after_setup=previous,after=after,scope='local Linux only')
    print(result,flush=True)
    (source/'peers.json').write_text(json.dumps(result,indent=2))
    fresh.close()
