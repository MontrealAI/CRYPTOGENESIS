"""Extend the pinned r11 Linux fixture in a disposable CI copy. No production overrides."""
from pathlib import Path
import hashlib
import sys

def prepare(folder):
    fixture=folder/'test_linux.py'
    text=fixture.read_text()
    if hashlib.sha256(text.encode()).hexdigest()!='90661742aa77a5dfceb08b4a3e860a44c8975e6288c182337cd4f3da5209fac8':
        raise ValueError('different wallet fixture')
    # Keep the native validators, authenticated feeds, workers and API assertions.
    # Replace only the two direct listener launches and extend through a fourth block.
    text=text.replace('range(1,4):','range(1,5):')
    left=text.index('    front = launch(EDGE')
    right=text.index('    for uid,private',left)
    text=text[:left]+HARNESS+"""
    listener.close()
    a=Role('a',EDGE,WORK,24107,d,conf,channel,port)
    a.enable()
"""+text[right:]
    text=text.replace("    stop(front)", """    a.compare(txid,proof)
    a.disable()
    # Keep the disabled manager for a later explicit failback.
    a.node('stop')
    require(not opened(port),'primary still listening')""")
    left=text.index('    launch(ALT,')
    right=text.index('    port,ctx =',left)
    text=text[:left]+"""
    second.close()
    b=Role('b',ALT,PAY,24108,certs,conf2,channel2,port2)
    b.enable()
"""+text[right:]
    text=text.replace('    public = Path(',EXTRA+'    public = Path(')
    text=text.replace("    files = sorted(public.iterdir())","""    for name in ('4.json','seal-4.json'):
        shutil.copyfile(raw/name,public/name)
    (public/'second.json').write_bytes(codec.canonical(next_proof))
    files = sorted(public.iterdir())""")
    fixture.write_text(text)


HARNESS="""
    import json
    def opened(number):
        with socket.socket() as s:
            s.settimeout(.4)
            return s.connect_ex(('127.0.0.1',number))==0
    class Role:
        def __init__(self,name,edge,work,user,certs,conf,channel,port):
            self.port,self.user=port,user
            self.base=directory(name+'-observer',user)
            self.control=directory(name+'-console',edge,user,0o2710)/'control'
            config=directory(name+'-config',0,mode=0o755)
            self.file=config/'approval.json'
            for source,dest in [(certs/'edge.pem','fullchain.pem'),(conf,'binding.json')]:
                shutil.copyfile(source,config/dest)
                (config/dest).chmod(0o644)
            shutil.copyfile(certs/'edge.key',config/'tls.key')
            credential(config/'tls.key',edge)
            binding=json.loads(conf.read_bytes())
            self.record=dict(scope='TEST-wallet-https-v1',approved=True,decision='CI-only',operator=name,
                infrastructure='disposable',until=int(time.time())+900,observer=user,edge=edge,worker=work,
                validator=NODE,port=port,role='primary' if name=='a' else 'payments',
                binding=hashlib.sha256(conf.read_bytes()).hexdigest(),
                certificate=hashlib.sha256((certs/'edge.pem').read_bytes()).hexdigest(),
                **{k:binding[k] for k in ('chain','profile','first','gateway','origin')})
            self.record['from']=int(time.time())-10
            self.setup(binding)
            for uid in (edge,work,user):
                for f in [*(node/'private'/v for v in ROLES),self.file]:
                    flag='R_OK' if f!=self.file else 'W_OK'
                    require(run(uid,'-c','import os,sys; print(os.access(sys.argv[1],os.'+flag+'))',f)=='False','keys or approval accessible')
            require(run(user,'-c','import os,sys; print(os.access(sys.argv[1],os.R_OK))',config/'tls.key')=='False','TLS custody')
            self.manager=launch(edge,'-c',
                'import sys;from pathlib import Path;sys.path.insert(0,"/opt/role");import gatewayd;gatewayd.serve(*map(Path,sys.argv[1:]))',
                config,self.control,channel,certs/'ca.pem')
            wait(lambda:self.control.is_socket() and self.manager.poll() is None)
            self.refuse()
            self.approve(approved=False)
            self.refuse()
            self.approve(until=int(time.time())-1)
            self.refuse()
            self.approve(gateway='https://wrong.invalid')
            self.refuse()
            self.approve(certificate='f'*64)
            self.refuse()
            self.approve(binding='f'*64)
            self.refuse()
            self.approve(validator=edge)
            self.refuse()
            self.approve()
            self.refuse(uid=work)
            self.refuse('enable',pin='0'*64)
            self.refuse('enable',tip='0'*64)
            self.refuse('enable',chain='other')
            require(self.call()['state']=='off' and not opened(port),'default on')
            print('PASS',name,'default off, missing, expired, wrong host, key isolation, UID, changed consent, mismatched checkpoint and chain refused',flush=True)

        def node(self,*args):
            return run(self.user,'-c',
                'import os,sys;os.environ["OMEGA_HOME"]=sys.argv[1];os.execv(sys.executable,[sys.executable,"-IB","/opt/role/control.py",*sys.argv[2:]])',
                self.base/'home',*args)

        def setup(self,binding):
            self.node('setup','--source',raw,'--first',binding['first'],'--profile',binding['profile'],
                      '--head',digest(wallet.read_json(raw/'head.json')))
            self.node('start')
            stack.callback(self.node,'stop')

        def approve(self,**kw):
            self.file.write_text(json.dumps(dict(self.record,**kw)))
            self.file.chmod(0o644)
            self.pin=hashlib.sha256(self.file.read_bytes()).hexdigest()

        def call(self,op='status',uid=None,pin=None,tip='',chain=''):
            cmd='''import sys,json
from pathlib import Path
sys.path.insert(0,'/opt/role')
import gateway,control
gateway.CONTROL=Path(sys.argv[1])
control.HOME=Path(sys.argv[2])
state={}
if sys.argv[3]=='enable':
    state=control.read(control.HOME/'status.json')
    state['writer']=control.running()
    if sys.argv[5]:state['checkpoint']=sys.argv[5]
    if sys.argv[6]:state['chain']=sys.argv[6]
try:
    print(json.dumps(gateway.request(sys.argv[3],state,sys.argv[4])))
except (OSError,ValueError):
    print('null')'''
            return json.loads(run(uid or self.user,'-c',cmd,self.control,self.base/'home',op,pin or getattr(self,'pin',''),tip,chain))

        def refuse(self,*args,**kw):
            require(self.call(*args,**kw) is None and not opened(self.port),'refusal failed')

        def enable(self):
            require(self.call('enable')['state']=='listening','activation')
            wait(lambda:opened(self.port))

        def disable(self):
            require(self.call('disable')['state']=='off' and not opened(self.port),'shutdown')

        def compare(self,txid,proof):
            wait(lambda:wallet.read_json(self.base/'home/status.json').get('checkpoint')==digest(wallet.read_json(raw/'head.json')))
            out=self.base/txid
            self.node('receipt',txid,out)
            require(out.read_bytes()==codec.canonical(proof),'observer and gateway disagree')
"""

EXTRA="""
    b.compare(txid,proof)
    prior_checkpoint=digest(wallet.read_json(raw/'head.json'))
    next_tx=chain.transaction('transfer',account,dict(to='recipient',amount=3))
    env=ledger.envelope(next_tx,wallet.sign_message(C,keys['applicant'],ledger.tx_message(next_tx)))
    tx2=submission.transaction_id(env)
    require(api('/send',env)['id']==tx2,'new payment')
    replay=observe(4)
    run(PUBLISH,*replay,'--feed',d/'post2')
    next_proof=api('/proof/'+tx2)
    b.compare(tx2,next_proof)
    require(api('/send',env)['id']==tx2 and api('/proof/'+txid)==proof and
            chain.state['accounts'][account]['balance']==72 and chain.state['accounts']['recipient']['balance']==11
            and chain.state['accounts']['fees']['balance']==41 and chain.tip in run(PUBLISH,*replay),'economic continuity')
    print('PASS h4, original receipt byte-identical, new payment, two observers, same chain and signer-free replay',txid,tx2,flush=True)
    b.file.unlink()
    wait(lambda:not opened(port2))
    b.approve()
    require(b.call()['state']=='off','renewal reused consent')
    b.enable()
    require(api('/proof/'+tx2)==next_proof,'restart receipt')
    # B remains available until A has caught up. Neither route can issue grants.
    (home/'state/PAUSE_GRANTS').touch()
    credential(home/'state/PAUSE_GRANTS',WORK)
    restored_primary=start()
    a.node('start')
    a.compare(tx2,next_proof)
    a.refuse('enable',tip=prior_checkpoint)
    require(api('/proof/'+tx2)==next_proof and api('/availability')['faucet']=='paused',
            'alternate unavailable during primary recovery')
    a.enable()
    port,ctx=a.port,ssl.create_default_context(cafile=str(d/'ca.pem'))
    wait(lambda:api('/head'))
    require(api('/availability')['faucet']=='paused','failback grants')
    require(api('/send',env)['id']==tx2 and api('/proof/'+tx2)==next_proof and
            api('/proof/'+txid)==proof,'failback receipt or retry')
    b.disable()
    require(not opened(port2),'alternate still listening')
    print('PASS primary h3 refused, h4 verified before failback, payments-only alternate available throughout recovery',flush=True)
    for h in range(1,5):
        require(api('/round/'+str(h))['seal']==wallet.read_json(raw/f'seal-{h}.json'),'public seal')
    a.disable()
    stop(restored_primary)
    print('PASS A to B to A, grants paused, old and new receipt bytes and 4 public seals',flush=True)
    print('PASS revocation, no automatic reactivation, fresh consent, old receipt, explicit stop',flush=True)
"""

if __name__=='__main__':
    prepare(Path(sys.argv[1]))
