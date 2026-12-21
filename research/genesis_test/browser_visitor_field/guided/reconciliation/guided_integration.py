"""Disposable native-browser integration of the signer-free edge. Fixture-only sponsor."""
import sys,os,subprocess,ssl,secrets,time,threading,base64
from pathlib import Path
import gateway as g
fixture=Path(os.environ['EXACT_FIXTURE'])
lib=Path(os.environ['STOCK'])/'candidate'/'web'
sys.argv[:]=[sys.argv[0],str(lib),'--dynamic','--single','--named-payee']
prefix=fixture.read_text().split("if __name__=='__main__':")[0]
exec(compile(prefix,str(fixture),'exec'))
# The clean-checkout runner selects the local four-process fixture.
stock_run=os.environ.get('DISPOSABLE_STOCK_RECOVERY')=='1'
if stock_run:
    bridge=Path(__file__).resolve().parents[2]/'stock_recovery/guarded.py'
    exec(compile(bridge.read_bytes(),str(bridge),'exec'))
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
bsha=render(Path(os.environ['EDGE_SOURCE_DIR'])/'gateway.py',d/'closed',
    Path(os.environ['DYNAMIC_MODULE_DIR']),Path(os.environ['GUIDED_MODULE']),
    p,build,ends_at=end,disposable=True)
for name in ['verify.js','entrance.mjs','wallet.mjs','journey.mjs']:
    subprocess.run(['node','--check',build/name],check=True)
code=secrets.token_urlsafe(32)
c=dict(scope=secrets.token_hex(32),accessDigest=g.sha(code.encode()),cookieKey=secrets.token_hex(32),expires=end,
        build=str(build),buildSha256=bsha,proofs=str(proofs),mailbox=str(mail))
print('Disposable guided build SHA256',bsha,flush=True)
app=g.App(c,disposable=True)
posts=[]
class Observed(g.handler(app)):
    def do_POST(self):
        if self.path in ('/operations/grant','/operations/pay'):
            posts.append(self.path)
        return super().do_POST()
edge.RequestHandlerClass=Observed
threading.Thread(target=edge.serve_forever,daemon=True).start()
proc=subprocess.Popen(['python',os.environ['EDGE_BROWSER_DRIVER'],origin],stdin=subprocess.PIPE,text=True)
proc.stdin.write(code+'\n');proc.stdin.close()
granted=False;paid=False
def mark(id):
    temp=mail/'status'/'.update'
    temp.write_bytes(g.canon(dict(id=id,status='Finalized')))
    temp.replace(mail/'status'/(id+'.json'))
while proc.poll() is None:
    if not granted and (mail/'grant-request.json').is_file() and (d/'allow-native-grant').is_file():
        g_req=g.parse((mail/'grant-request.json').read_bytes())
        txid=journal.grant_fresh(g_req['body'],g_req['proof'],lambda msg: wallet.sign_message(crypto,keys['sponsor'],msg),sponsor='sponsor',amount=100,max_grants=1,ttl_blocks=12)
        grant_id=txid
        assert len(rows)==3
        grant,=fixture.seals[2]['native_block']['body']['transactions']
        assert submission.transaction_id(grant)==grant_id
        assert g.sha(g.canon({k:grant[k] for k in ('body','proof')}))==g_req['id']
        pub();mark(g_req['id']);granted=True
    if not paid and (mail/'payment.wire.json').is_file():
        txid=journal.payment((mail/'payment.wire.json').read_bytes())
        assert len(rows)==4 and journal.reconcile(txid)['status']=='Finalized'
        pub();mark(txid);paid=True
    tm.sleep(.15)
edge.shutdown();edge.server_close()
assert proc.wait()==0 and granted and paid and len(ids)==1
assert sum(a[0] for a in snapshot()['rows'][-1]['accounts'].values())==10000
assert posts==['/operations/grant','/operations/pay']
assert ids==[txid] and txid!=grant_id
proof=port.payment_receipt(parts(),stockpins,txid)
assert proof['amount']==7 and proof['fee']==9 and proof['signed']==3
if stock_run:
    stack.close()
    assert all(seat.pipe.p.returncode==0 for seat in channels.values())
    print('PASS exact grant and payment recovered with one POST each')
print('PASS: actual browser through exact hardened edge, one native grant, one signed payment, independently verified disposable Block 4, 10000 TEST.')
