"""Loopback-only TEST fixture. Never use an operational chain, keys or routing."""
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from base64 import b32encode,b64encode
from contextlib import contextmanager
import ssl, threading, os, copy, re
root=Path.cwd()
fixture_src=Path(os.environ['BASE_SOURCE_DIR'])/'research/genesis_test/browser_return/exercise.py'
exec(fixture_src.read_text().split('with subprocess.Popen')[0])
stockpins=copy.deepcopy(pins)
def cid(b):
    if isinstance(b,str): b=b.encode()
    return 'b'+b32encode(bytes([1,85,18,32])+sha256(b).digest()).decode().lower().rstrip('=')
def raw(o): return json.dumps(o,sort_keys=True,separators=(',',':')).encode()
room='e'*64
roster=[]; ids=[]; requests=[]
state_lock=threading.Lock()
withdraw=False
dynamic='--dynamic' in sys.argv
single='--single' in sys.argv
named='--named-payee' in sys.argv
assert (not single or dynamic) and (not named or single)
if dynamic:
    from adapter import Journal
    rows.append(include(sign('bob','alice',5)))
    pinned_floor=dict(stockpins,height=2,tip=fixture.ledger.tip,head=sha256(canonical(rows[-1][0])).hexdigest())
    def native_submit(wire):
        item=json.loads(wire)
        assert wire==canonical(item)
        if item['body']['kind']=='transfer': ids.append(submission.transaction_id(item))
        rows.append(include(item))
    def receipt_from_native(txid):
        return port.payment_receipt(parts(),stockpins,txid)
    journal=Journal(root/('dynamic-journal-'+__import__('uuid').uuid4().hex+'.sqlite'),initial.chain_id,lambda:fixture.ledger,native_submit,receipt_from_native)
from functools import lru_cache
@lru_cache(maxsize=None)
def feed_for(height):
    return _build_feed(height)
def _build_feed(read_height=None):
    out={}
    def put(obj):
        if not isinstance(obj,bytes): obj=obj.encode()
        name=cid(obj); out[name]=obj; return name
    history=parts()
    p=put(history.pop('profile')); prev=None; h=0
    manifest={'schema':'join-native-history-1','profile':p}
    count=read_height or len(history['seals'])
    for j in range(count):
        h=j+1
        d={k:put(v[j]) for k,v in history.items()}
        if h==1: manifest.update({k:[v] for k,v in d.items()})
        assert all(len(out[k])<=1048576 for k in d.values())
        prev=put(raw(dict(d,schema='node-native-chunk-1',height=h,profile=p,previous=prev)))
    stockpins['cid']=cid(raw(manifest))
    # IDs read from the actual native browser recovery result, never passed as verification verdicts.
    last=snapshot()['rows'][h-1]
    return raw(dict(schema='node-native-feed-2',entries=[dict(chain=initial.chain_id,height=h,cid=prev,tip=last['receipt']['block_hash'],ids=last['ids'])])), out
def attach_server(primary,base):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*a,**kw): super().__init__(*a,directory=base,**kw)
        def log_message(self,fmt,*a): pass
        def end_headers(self):
            self.send_header('Access-Control-Allow-Origin','*')
            super().end_headers()
        def reply(self,status,body=b'',typ='application/json'):
            self.send_response(status); self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def do_GET(self):
            path=self.path.split('?')[0]
            if path.startswith(('/feed/','/ipfs/')):
                with state_lock:
                    if primary and withdraw: return self.reply(503)
                    feed, blobs=feed_for(len(rows))
                    if path.startswith('/feed/'): return self.reply(200,feed)
                    b=blobs.get(path.split('/')[-1])
                    return self.reply(200,b,'application/octet-stream') if b else self.reply(404)
            return super().do_GET()
        def do_POST(self):
            try:
                n=int(self.headers.get('Content-Length','0')); assert 0<n<131072
                s=self.rfile.read(n)
                item=json.loads(s); assert self.path in ('/grant','/pay')
                with state_lock:
                    if dynamic:
                        if self.path=='/grant':
                            txid=journal.grant_fresh(item['body'],item['proof'],lambda msg: wallet.sign_message(crypto,keys['sponsor'],msg),sponsor='sponsor',amount=100,max_grants=1 if named else 3,ttl_blocks=12)
                        else:
                            if named:
                                body=item['body']; pay=body['payload']
                                assert (body['kind']=='transfer' and body['actor'].startswith('wallet-')
                                        and body['actor'] in fixture.ledger.state['accounts']
                                        and pay==dict(to='alice',amount=7,fee=9))
                            txid=journal.payment(s)
                        requests.append(self.path)
                        return self.reply(503 if self.path=='/pay' else 200,raw(dict(id=txid)))
                    if self.path=='/grant':
                        body,proof=item['body'],item['proof']
                        msg=checked_message(fixture.ledger,initial.chain_id,roster,body,proof)
                        item=ledger.envelope(body,wallet.sign_message(crypto,keys['sponsor'],msg),proof=proof)
                    else:
                        assert canonical(item)==s
                        ids.append(submission.transaction_id(item))
                    rows.append(include(item)); requests.append(self.path)
                    if self.path=='/pay':
                        # A 503 simulates the loss of an acknowledgement after native commit.
                        return self.reply(503,b'{}')
                return self.reply(200,b'{}')
            except Exception as exc:
                print('fixture POST refused',self.path,type(exc).__name__,str(exc),flush=True); self.reply(400)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(root/'tls.crt',root/'tls.key')
    server.socket=context.wrap_socket(server.socket,server_side=True)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return 'https://127.0.0.1:'+str(server.server_port)
def write_candidate(base,profile):
    js=(Path('closed')/'verify.js').read_text().replace('const PROFILE = null','const PROFILE = '+json.dumps(profile),1)
    if single:
        condition="PROFILE.origins.length>=2&&PROFILE.origins.length<=4"
        assert js.count(condition)==1
        js=js.replace(condition,"(PROFILE.readMode==='private-single-test' ? PROFILE.origins.length===1 : "+condition+")")
    # Only a dedicated disposable bridge is changed; design deliberately has no live bindings.
    js=js.replace('PROFILE,recover,payment,null)',"""PROFILE,recover,payment,{
      chain:PROFILE.pins.chain,head:PROFILE.pins.head,
      get roster(){return globalThis.disposableRoster},
      grant:async body=>{const r=await fetch('/grant',{method:'POST',body:JSON.stringify(body)});if(!r.ok)throw Error('grant')},
      submit:async body=>{const r=await fetch('/pay',{method:'POST',body});if(!r.ok)throw Error('unknown')},
    })""")
    if dynamic:
        js=js.replace('PROFILE,recover,payment,{','({...PROFILE,wallet:"visitor-disposable-1",pins:{...PROFILE.pins,...'+json.dumps(pinned_floor)+'},funding:{ttlBlocks:12}}),recover,payment,{')
        js=js.replace('chain:PROFILE.pins.chain,head:PROFILE.pins.head,', 'chain:PROFILE.pins.chain,head:'+json.dumps(pinned_floor['head'])+',funding:{ttlBlocks:12},')
    if named:
        js=js.replace('funding:{ttlBlocks:12},','funding:{ttlBlocks:12},privateRecipient:PROFILE.privateRecipient,')
    (base/'verify.js').write_text(js)
    integrity='sha384-'+b64encode(__import__('hashlib').sha384(js.encode()).digest()).decode()
    for name in ['index.html','fr.html']:
        html=(Path('closed')/name).read_text()
        page,n=re.subn('integrity="sha384-[A-Za-z0-9+/=]+"', 'integrity="'+integrity+'"',html)
        assert n==1
        origins=' '.join(profile['origins'])
        page=page.replace("connect-src 'self';",f"connect-src 'self' {origins};")
        (base/name).write_text(page)
if __name__=='__main__':
    import shutil
    f=Path('dynamic-fixture' if dynamic else 'fixture').resolve()
    if not f.exists(): shutil.copytree('closed',f)
    if dynamic:
        for name in ('entrance.mjs','journey.mjs','wallet.mjs'):
            shutil.copyfile(Path(os.environ['DYNAMIC_MODULE_DIR'])/name,f/name)
    primary=attach_server(True,f)
    alternate=primary if single else attach_server(False,f)
    closed=attach_server(False,Path('closed').resolve())
    feed_for(len(rows))
    routes=[primary] if single else [primary,alternate]
    rendered=dict(pins=stockpins,origins=routes,mode='certified-history',wallet='disposable-return-1',room=room)
    if single: rendered['readMode']='private-single-test'
    if named: rendered['privateRecipient']='alice'
    write_candidate(f,rendered)
    print(('Single read route (no failover claim)' if single else 'Primary and replacement read routes')+' ready on loopback HTTPS',flush=True)
    # Test driving uses separate process to allow the system Python Playwright installation.
    worker=subprocess.Popen(['python',str(Path(__file__).with_name('driver.py')),primary,alternate,closed,initial.chain_id,str(int(dynamic)),str(int(single)),str(int(named))],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
    for line in worker.stdout:
        op,payload=json.loads(line)
        if op=='enroll':
            assert not dynamic
            roster.append(payload)
        if op=='withdraw': withdraw=True
        if op=='evidence':
            reread=snapshot()['rows'][-1]
            proof=port.payment_receipt(parts(),stockpins,ids[0])
            grants=1 if named else (3 if dynamic else 2)
            assert requests==['/grant']*grants+['/pay']
            assert len(ids)==1 and proof['amount']==7 and proof['fee']==9 and proof['signed']==3
            if named: assert next(item for item in fixture.seals[-1]['native_block']['body']['transactions'])['body']['payload']['to']=='alice'
            assert sum(a[0] for a in reread['accounts'].values())==10000
            if dynamic:
                assert journal.reconcile(ids[0])['status']=='Finalized'
            print(f"Native audit: {len(rows)} certified heights, {grants} grants, 1 settlement, native 3-of-4, 2 witnesses, 10,000 TEST conserved",flush=True)
        if op=='log': print(payload,flush=True)
        if op!='log': worker.stdin.write('ok\n');worker.stdin.flush()
    sys.exit(worker.wait())

