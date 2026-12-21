"""Disposable native-browser integration of the signer-free edge. Fixture-only sponsor."""
import sys,os,subprocess,ssl,secrets,time,threading,base64
from pathlib import Path
import gateway as g
fixture=Path(os.environ['EXACT_FIXTURE'])
lib=Path(os.environ['STOCK'])/'candidate'/'web'
sys.argv[:]=[sys.argv[0],str(lib),'--dynamic','--single','--named-payee']
prefix=fixture.read_text().split("if __name__=='__main__':")[0]
exec(compile(prefix,str(fixture),'exec'))
import time as tm
d=Path.cwd()
tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(d/'tls.crt',d/'tls.key')
edge=g.EdgeServer(('127.0.0.1',0),None,tls)
origin='https://127.0.0.1:'+str(edge.server_port)
p=dict(origin=origin,room=room,readerPins=stockpins,walletFloor=pinned_floor,genesisSha256='1'*64,sponsorTTLBlocks=12,recipient='alice')
proofs=d/'proofs';(proofs/'snapshots').mkdir(parents=True)
mail=d/'mail';(mail/'status').mkdir(parents=True,mode=0o700);mail.chmod(0o700)
def pub():
    feed,blobs=feed_for(len(rows))
    stage=d/'stage';(stage/'objects').mkdir(parents=True)
    for n,b in blobs.items():(stage/'objects'/n).write_bytes(b)
    (stage/'feed.json').write_bytes(feed)
    last=__import__('json').loads(parts()['checkpoints'][-1])['statement']
    extra=dict(readerPins=stockpins,walletFloor=pinned_floor,height=len(rows),fresh=True,
        witnessIssuedAt=last['issued_at'],witnessValidUntil=last['valid_until'])
    (stage/'pins.json').write_bytes(g.canon(extra))
    manifest=''.join(g.sha(f.read_bytes())+'  '+str(f.relative_to(stage))+'\n' for f in sorted(stage.rglob('*')) if f.is_file()).encode()
    (stage/'SHA256SUMS').write_bytes(manifest)
    digest=g.sha(manifest)
    stage.rename(proofs/'snapshots'/digest)
    (proofs/'new.json').write_bytes(g.canon({'snapshot':digest}));(proofs/'new.json').replace(proofs/'current.json')
pub()
pinned_floor["cid"]=stockpins["cid"]
build=d/'rendered'
from guided_render import render
end=int(tm.time())+600
legacy=Path(os.environ['LEGACY_GUIDED_DIR'])
import hashlib,importlib.util
legacy_source_pins={'entrance.mjs':'5c1237dda2a865349cb6064f086af85ec17fd294fd378044d1ae3d8ebd3cb0ba',
      'guided_render.py':'eb6f87b06f394a784743c72c552c78f1765354a2dbdf02f1a979b55480db6b16'}
assert all(hashlib.sha256((legacy/n).read_bytes()).hexdigest()==h for n,h in legacy_source_pins.items())
spec=importlib.util.spec_from_file_location("exact_old_renderer",legacy/'guided_render.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
bsha=old.render(Path(os.environ['EDGE_SOURCE_DIR'])/'gateway.py',d/'closed',
    Path(os.environ['DYNAMIC_MODULE_DIR']),legacy/'entrance.mjs',
    p,build,ends_at=end,disposable=True)
for name in ['verify.js','entrance.mjs','wallet.mjs','journey.mjs']:
    subprocess.run(['node','--check',build/name],check=True)
code=secrets.token_urlsafe(32)
c=dict(scope=secrets.token_hex(32),accessDigest=g.sha(code.encode()),cookieKey=secrets.token_hex(32),expires=end,
        build=str(build),buildSha256=bsha,proofs=str(proofs),mailbox=str(mail))
app=g.App(c,disposable=True);edge.RequestHandlerClass=g.handler(app)
threading.Thread(target=edge.serve_forever,daemon=True).start()
proc=subprocess.Popen(['python',os.environ['EDGE_BROWSER_DRIVER'],origin],stdin=subprocess.PIPE,text=True)
proc.stdin.write(code+'\n');proc.stdin.close()
granted=False;paid=False;rotated=False
def mark(id):
    temp=mail/'status'/'.update'
    temp.write_bytes(g.canon(dict(id=id,status='Finalized')))
    temp.replace(mail/'status'/(id+'.json'))
while proc.poll() is None:
    if not rotated and (mail/'grant-request.json').is_file() and (d/'legacy-ack-lost').is_file():
        g_req=g.parse((mail/'grant-request.json').read_bytes())
        port_forward=edge.server_port
        edge.shutdown();edge.server_close()
        edge2=g.EdgeServer(('127.0.0.1',port_forward),None,tls)
        origin2='https://127.0.0.1:'+str(edge2.server_port)
        assert origin2==origin
        new_build=d/'returned'
        bsha2=render(Path(os.environ['EDGE_SOURCE_DIR'])/'gateway.py',d/'closed',
            Path(os.environ['DYNAMIC_MODULE_DIR']),Path(os.environ['GUIDED_MODULE']),
            dict(p,origin=origin2),new_build,ends_at=end,disposable=True,
            visitor_return={'id':g_req['id'],'account':g_req['body']['payload']['account']})
        app2=g.App(dict(c,build=str(new_build),buildSha256=bsha2),disposable=True)
        edge2.RequestHandlerClass=g.handler(app2)
        threading.Thread(target=edge2.serve_forever,daemon=True).start()
        (d/'upgrade-ready').write_text(g_req['id'])
        rotated=True
    if not granted and (mail/'grant-request.json').is_file() and (d/'allow-native-grant').is_file():
        g_req=g.parse((mail/'grant-request.json').read_bytes())
        txid=journal.grant_fresh(g_req['body'],g_req['proof'],lambda msg: wallet.sign_message(crypto,keys['sponsor'],msg),sponsor='sponsor',amount=100,max_grants=1,ttl_blocks=12)
        assert len(rows)==3
        pub();mark(g_req['id']);granted=True
    if not paid and (mail/'payment.wire.json').is_file():
        txid=journal.payment((mail/'payment.wire.json').read_bytes())
        assert len(rows)==4 and journal.reconcile(txid)['status']=='Finalized'
        pub();mark(txid);paid=True
    tm.sleep(.15)
if rotated: edge2.shutdown();edge2.server_close()
else: edge.shutdown();edge.server_close()
assert proc.wait()==0 and granted and paid and len(ids)==1
assert sum(a[0] for a in snapshot()['rows'][-1]['accounts'].values())==10000
print('PASS: actual browser through exact hardened edge, one native grant, one signed payment, independently verified disposable Block 4, 10000 TEST.')

