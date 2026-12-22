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
starter=os.environ.get("DISPOSABLE_BROWSER_STARTER_25")=="1"
public_sim=os.environ.get("DISPOSABLE_BROWSER_PUBLIC_SIM")=="1"
if public_sim:
    # This fixture has no CLI bind control. Do not extend the real gateway's allowlist.
    assert starter and edge.server_address[0]=="127.0.0.1" and p["genesisSha256"]!=g.GENESIS
amount=25 if starter else 100
max_grants=1
if starter:
    from adapter import StarterTranche
    from dataclasses import asdict
    bank=fixture.ledger.state["accounts"]["sponsor"]
    tranche=StarterTranche("sponsor",25,14,bank["nonce"],1,bank["balance"]-39)
    max_grants=tranche.first_nonce+tranche.max_grants
    starter_pin=sha256(canonical({"chain":initial.chain_id,**asdict(tranche)})).hexdigest()
    journal=Journal(d/"starter.sqlite",initial.chain_id,lambda:fixture.ledger,native_submit,receipt_from_native,
                    tranche=tranche,expected_tranche_pin=starter_pin)
    p["starterGrantTEST"]=25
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
bsha=g.render(d/'closed',Path(os.environ['DYNAMIC_MODULE_DIR']),p,build,disposable=True)
code=secrets.token_urlsafe(32)
c=dict(scope=secrets.token_hex(32),accessDigest=g.sha(code.encode()),cookieKey=secrets.token_hex(32),expires=int(tm.time())+600,
        build=str(build),buildSha256=bsha,proofs=str(proofs),mailbox=str(mail))
app=g.App(c,disposable=True)
handler=g.handler(app)
dropped=[]
operation_posts=[]
if starter:
    class DropFirstPaymentAck(handler):
        def do_POST(self):
            if self.path in ("/operations/grant","/operations/pay"):
                operation_posts.append(self.path)
            return super().do_POST()
        def respond(self,status,*args,**kwargs):
            if self.command=="POST" and self.path=="/operations/pay" and status==200 and not dropped:
                # Only after the unchanged edge accepts the request into its mailbox.
                dropped.append(True)
                self.close_connection=True
                return
            return super().respond(status,*args,**kwargs)
    handler=DropFirstPaymentAck
if public_sim:
    class NoCodeLoopbackVisitor(handler):
        def session(self):
            # Only this ephemeral fixture skips session checks; the real handler is unchanged.
            return True
        def do_POST(self):
            if self.path=="/session":
                return self.respond(404)
            return super().do_POST()
    handler=NoCodeLoopbackVisitor
edge.RequestHandlerClass=handler
threading.Thread(target=edge.serve_forever,daemon=True).start()
proc=subprocess.Popen(['python',os.environ['EDGE_BROWSER_DRIVER'],origin],stdin=subprocess.PIPE,text=True)
proc.stdin.write(('' if public_sim else code)+'\n');proc.stdin.close()
granted=False;paid=False
def mark(id):
    temp=mail/'status'/'.update'
    temp.write_bytes(g.canon(dict(id=id,status='Finalized')))
    temp.replace(mail/'status'/(id+'.json'))
while proc.poll() is None:
    if not granted and (mail/'grant-request.json').is_file():
        g_req=g.parse((mail/'grant-request.json').read_bytes())
        txid=journal.grant_fresh(g_req['body'],g_req['proof'],lambda msg: wallet.sign_message(crypto,keys['sponsor'],msg),sponsor='sponsor',amount=amount,max_grants=max_grants,ttl_blocks=12)
        assert len(rows)==3
        pub();mark(g_req['id']);granted=True
    if not paid and (mail/'payment.wire.json').is_file():
        txid=journal.payment((mail/'payment.wire.json').read_bytes())
        assert len(rows)==4 and journal.reconcile(txid)['status']=='Finalized'
        pub();mark(txid);paid=True
    tm.sleep(.15)
edge.shutdown();edge.server_close()
assert proc.wait()==0 and granted and paid and len(ids)==1
assert sum(a[0] for a in snapshot()['rows'][-1]['accounts'].values())==10000
print('PASS: actual browser through exact hardened edge, one native grant, one signed payment, independently verified disposable Block 4, 10000 TEST.')

if starter:
    assert dropped==[True] and operation_posts==["/operations/grant","/operations/pay"]
    assert g_req["body"]["payload"]["amount"]==25 and g_req["body"]["payload"]["fee"]==14
    print("PASS disposable browser 25 TEST, lost payment ACK, clean EN recovery and native H4 verification")
if public_sim:
    print("PASS explicit loopback public-mode simulation, no access code or session POST")
