"""Recheck archived receipt routes against a cold loopback provider. No operators."""
import functools, os, sys, threading, tempfile, subprocess, shutil
from contextlib import ExitStack
from pathlib import Path
from playwright.sync_api import sync_playwright
import http.server
from client import Static
from commission import app, encode, sha, read
from readback import retrieve, fetch
from urllib.request import Request, urlopen

folder = Path(sys.argv[1])
first, last = [read(folder/(k+'.json')) for k in ('first','last')]
full = read(folder/'browser.json')
with ExitStack() as stack:
    tmp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
    relay = subprocess.Popen(['node','relay.mjs',str(tmp/'store'),'19015'],stdout=subprocess.PIPE,text=True)
    stack.callback(relay.wait)
    stack.callback(relay.terminate)
    if 'ready' not in relay.stdout.readline():
        raise RuntimeError('Provider unavailable')
    threading.Thread(target=relay.stdout.read,daemon=True).start()
    base='http://127.0.0.1:19015'
    subprocess.run(['node','distribute.mjs',base],check=True)
    def serve(raw):
        from commission import rawid
        cid=rawid(raw)
        with urlopen(Request(base+'/ipfs/'+cid+'?format=raw',data=raw,method='PUT'),timeout=10) as res:
            if res.status!=200:
                raise ValueError('Store')
        return cid
    profile={k:full[k] for k in ('genesis','chain','pin','policy')}
    for pins in (first,last):
        root=dict(schema='join-native-history-1',profile=serve(encode(profile)))
        for key in ['seals','checkpoints','receipts']:
            root[key]=[serve(encode(obj)) for obj in full[key][:pins['height']]]
        if serve(encode(root))!=pins['cid'] or retrieve(fetch(base),read('app.json'),pins)['chain']!=first['chain']:
            raise ValueError('Root mismatch')
    entry=shutil.copytree('launch',tmp/'entry')
    paths=[base,'http://127.0.0.1:19016']
    session=encode(dict(**app(),format='field-1',pins=first,providers=paths,relays=paths,direct=False,ice=[]))
    (entry/'session.json').write_bytes(session)
    server=stack.enter_context(http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Static,directory=str(entry))))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    stack.callback(server.shutdown)
    pw=stack.enter_context(sync_playwright())
    for pins,amount in [(first,'1 TEST'),(last,'11 TEST')]:
        b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
        z=b.new_page()
        z.set_default_timeout(80000)
        z.goto('http://127.0.0.1:%s/#'%server.server_port+sha(session)+'/receipt/'+pins['cid']+'/'+pins['ids'][0])
        z.locator('#outcome').wait_for()
        z.wait_for_function("verified&&state==='final'")
        if z.locator('#sum').inner_text()!=amount or pins['ids'][0] not in z.locator('#identity').text_content():
            raise ValueError(('Wrong receipt',z.locator('#sum').inner_text(),z.evaluate('paid.id'),pins['ids'][0]))
        print('Historical receipt',pins['height'],z.evaluate('metrics.ipfs'),flush=True)
        b.close()
    # A new profile with only the payment ID cannot construct a new transfer.
    import json
    b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
    z=b.new_page()
    topics=[]
    def observe(socket):
        socket.on('framesent',lambda raw:topics.append(json.loads(raw)[0].split('/')[-1]))
    z.on('websocket',observe)
    z.goto('http://127.0.0.1:%s/#'%server.server_port+sha(session)+'/payment/'+last['ids'][0])
    z.locator('#outcome').wait_for()
    z.wait_for_function("message==='absent'&&state==='pending'")
    z.wait_for_timeout(6200)
    if (not z.locator('#send').is_hidden() or not z.locator('#copy').is_hidden()
        or 'Do not send again' not in z.locator('#message').inner_text()
        or 'lookup' not in topics or set(topics)-{'listen','lookup'}):
        raise ValueError('Missing state did not remain read only')
    print('Lost local state. Read-only lookups',topics.count('lookup'),'submissions',topics.count('intent'))
    b.close()
