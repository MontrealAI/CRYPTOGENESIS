"""Process-separated scanner, validator votes, witness locks, holder wallets and interrupted delivery."""
from pathlib import Path
import json,sys,subprocess,tempfile,os,contextlib,shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from runtime import *
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack

def emit(path,data):
    path.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')

class Child:
    def __init__(self,name,folder):
        self.name=name
        self.folder=folder
        self.fd=os.memfd_create('ephemeral-test',os.MFD_ALLOW_SEALING) if name!='ReadOnly' else -1
        self.process=None
        self.run()
    def run(self):
        assert self.process is None
        self.process=subprocess.Popen([sys.executable,'-IB',str(FOLDER/'runtime.py'),PROFILE,self.name,
            str(self.folder),str(self.fd)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            pass_fds=(self.fd,) if self.fd>=0 else (),env={**os.environ,'TMPDIR':str(self.folder)})
    def ask(self,op,data=None,*,refuse=False,crash=False):
        p=self.process
        p.stdin.write(json.dumps([op,data,crash],separators=(',',':')).encode()+b'\n');p.stdin.flush()
        result=p.stdout.readline()
        if crash:
            assert not result and p.wait(timeout=4)==19,(self.name,'crash refused',result[:100])
            self.finish()
            return
        if op=='exit':return
        if not result:raise RuntimeError((self.name,op,'no response',p.poll()))
        answer=json.loads(result)
        if refuse:
            need('refusal' in answer,op+' did not refuse')
            return answer['refusal']
        if 'refusal' in answer:raise ValueError((self.name,op,answer['refusal']))
        return answer['ok']
    def finish(self):
        if self.process is not None:
            p=self.process
            if p.poll() is None:
                try:self.ask('exit');p.wait(timeout=8)
                except (BrokenPipeError,subprocess.TimeoutExpired):
                    p.kill();p.wait()
            with contextlib.suppress(BrokenPipeError):p.stdin.close()
            p.stdout.close()
            self.process=None
    def close(self):
        self.finish()
        if self.fd>=0:os.close(self.fd)

def experiment(destination):
    candidate=PROFILE=='successor'
    destination.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix='isolated-') as d,ExitStack() as stack,ThreadPoolExecutor(5) as pool:
        d=Path(d)
        allroles=OWNERS+ROLES+VS
        party={}
        def add(n):
            party[n]=Child(n,d)
            stack.callback(party[n].close)
        for n in allroles:add(n)
        need(len(set(p.process.pid for p in party.values()))==len(allroles),'non-distinct processes')
        def call(n,op,x=None,**kw):return party[n].ask(op,x,**kw)
        def multi(names,op,x=None):
            return dict(zip(names,pool.map(lambda n:call(n,op,x),names)))
        refusals={}
        def reject(label,n,op,x,reason=None):
            before=call(n,'status')
            s=call(n,op,x,refuse=True)
            assert before==call(n,'status')
            if reason:assert reason in s,(s,reason)
            refusals[label]=s
        def restart(n,state=None):
            party[n].finish();party[n].run()
            current=call(n,'start',seal)
            assert state is None or current==state
            return current
        policies=multi(allroles,'policy')
        opening=instrument(policies)
        seal=dict(body=opening,approvals=multi(SEAL,'endorse',opening))
        # No keys leave their workers. The conductor builds a validating reference with public input only.
        reference=Framed(seal,crypto())
        states=[status(reference)]
        assert states[0]['owners']['Owner']==52200000000000000 and states[0]['created']==0
        workers=VS+WS+BORDER+['Saver']
        assert len(set(workers))==len(workers)
        for n in set(allroles)-set(workers):party[n].finish()
        assert all(x==states[0] for x in multi(workers,'start',seal).values())
        assert call('V1','exclusive',seal)
        print(PROFILE,'sealed',len(allroles),'roles',len(workers),'stores',flush=True)
        def act(name,ref,roles,fn):
            body=reqbody(reference,name,fn(ref))
            return dict(body=body,approvals=multi(roles,'act',body))
        flags=[]
        def append(tx,other=None):
            height=reference.height+1
            proposed=call('V2','propose',tx)
            assert proposed==reference.prepare_block([tx])
            voters=VS[:3] if height<=7 else VS[1:]
            witnesses=WS[:2] if height<=7 else WS[1:]
            if height==8:
                # Lock before reply, kill the voter and validate the *persisted* vote after restart.
                call('V2','vote',proposed,crash=True)
                restart('V2',states[-1])
                context={k:proposed[k] for k in ['height','chain_id','parent_hash']}
                prior=call('V2','pending',context)['record']
                assert prior['proposal']==proposed
                otherbody=call('V3','propose',other)
                assert L.block_id(otherbody)!=L.block_id(proposed)
                reject('different valid proposal after voter crash','V2','vote',otherbody,'durably locked')
                reject('stopped validator after restart','V1','vote',proposed,'signing stopped')
                flags.append('durable vote recovered')
            votes=multi(voters,'vote',proposed)
            if height==8:assert votes['V2']==prior['vote']
            for vote in votes.values():reference.validate_vote(proposed,vote)
            block=dict(body=proposed,certificate={k:v['signatures'] for k,v in votes.items()})
            if height==1:
                weak=deepcopy(block);weak['certificate'].pop('V3')
                reject('two of four votes before witnessing','W1','witness',weak)
            if height==8:
                reject('stopped witness after restart','W1','witness',block,'signing stopped')
                saved=call('W2','witness',block)
                restart('W2',states[-1])
                assert saved==call('W2','witness',block)
                flags.append('durable witness endorsement recovered')
            frame=dict(block,witnesses=multi(witnesses,'witness',block))
            if height==1:
                weak=deepcopy(frame);weak['witnesses'].pop('W2')
                reject('one of three witnesses','V2','commit',weak,'quorum absent')
                weak=deepcopy(frame);weak['certificate'].pop('V3')
                reject('two of four votes at commit','V2','commit',weak)
            reference.commit(frame);states.append(status(reference))
            if height==2:
                call('V1','commit',frame,crash=True)
                restart('V1',states[-1])
                assert call('V1','commit',frame)==dict(state=states[-1],prior=True)
                flags.append('committed frame survived lost reply')
            others=[n for n in workers if not (height==2 and n=='V1')]
            received=multi(others,'commit',frame)
            for v in received.values():assert not v['prior'] and v['state']==states[-1]
            if height==2:
                changed=deepcopy(frame);changed['witnesses'].pop('W1')
                reject('different data for committed height','V1','commit',changed,'already committed')
            print(PROFILE,height,tx['body'].get('action','transfer'),states[-1]['created'],flush=True)
        def archive_at(name):
            target=destination/(name+'.archive')
            m=call('V3','archive',str(target))
            assert m==archive_pin(target,reference.height)
            return dict(path=str(target),pin=m,tip=reference.tip,checkpoint0=head(reference))
        append(act('reserve','SEC',BORDER,terms))
        append(act('earn','SEC',VERIFY,delivery))
        append(act('settle','SEC',EXEC,settle))
        assert states[3]['owners']['Supplier']==4000
        first=call('Supplier','pay','first')
        reject('already signed supplier intent','Supplier','pay','first','already authorized')
        if candidate:
            a3=archive_at('through3')
            # Supplier misses the commit reply. Discard its process before H4 finalization.
            party['Supplier'].finish();workers.remove('Supplier')
        append(first)
        reject('stale payment retransmission','V2','propose',first)
        if candidate:
            # Supplier must return to the correct local, certified parent to consent to the next order.
            restart('Supplier',states[3])
            reject('intent missing on earlier suffix','Supplier','locate',dict(anchor=a3,id='first'),'no unique')
            a4=archive_at('through4')
            a4['checkpoint0']=a3['checkpoint0']
            receipt=call('Supplier','locate',dict(anchor=a4,id='first'))
            assert receipt['height']==4 and receipt['amount']==2300
            assert call('Supplier','commit',call_frame(a4,4))==dict(state=states[4],prior=False)
            workers.append('Supplier')
            flags.append('one archived receipt after interrupted response')
            append(act('reserve','RISK',BORDER,terms))
            assert states[5]['reserved']==1000000 and states[5]['escrow']==1000
            append(act('earn','RISK',VERIFY,delivery))
            assert states[6]['created']==4000
            append(act('settle','RISK',EXEC,settle))
            assert states[7]['owners']['Supplier']==1002699 and states[7]['owners']['Buyer']==1300
            assert states[7]['escrow']==states[7]['reserved']==0
            a7=archive_at('through7')
            for n in ['V1','W1']:assert call(n,'stop')
            # Every active process closes. The test advances a local scenario label only.
            for n in workers:party[n].finish()
            assert all(x.process is None for x in party.values())
            previous=states[7]
            for n in workers:party[n].run()
            assert all(x==previous for x in multi(workers,'start',seal).values())
            assert call('Supplier','locate',dict(anchor=dict(a7,checkpoint0=a3['checkpoint0']),id='first'))==receipt
            before=call('Supplier','status')
            reject('prior intent after return','Supplier','pay','first','already authorized')
            assert call('Supplier','status')==before
            flags.append('all active processes relaunched on a later simulated visit')
            two=call('Supplier','pay','spare')
            three=call('Buyer','pay','save')
            append(two,three);append(three)
            append(call('Buyer','pay','repay'))
            assert states[-1]['owners']=={'Owner':OPEN,'Buyer':898,'Supplier':1002619,'Saver':479,'Carrier':4}
        terminal=archive_at('terminal')
        assert all(x==status(reference) for x in multi(workers,'status').values())
        add('ReadOnly')
        assert call('ReadOnly','restore-observer',dict(anchor=terminal,seal=seal))==states[-1]
        reject('restored observer has no vote','ReadOnly','vote',{},'no signing role')
        flags.append('verified native observer bootstrap')
        for label,key,val in [('wrong trusted origin','checkpoint0',dict(terminal['checkpoint0'],chain_id='other')),
                            ('wrong terminal pin','tip','other'),
                            ('changed archive pin','pin',dict(terminal['pin'],digest='a'*64))]:
            reject(label,'Saver','probe',dict(terminal,**{key:val}))
        path=d/'short.test'
        path.write_bytes(Path(terminal['path']).read_bytes()[:-8])
        reject('truncated archive','Saver','probe',dict(terminal,path=str(path),pin=None))
        if candidate:
            reject('earlier archive against later checkpoint','Saver','probe',dict(a3,checkpoint0=a7['checkpoint0']),'stops before')
            assert call('Supplier','locate',dict(anchor=dict(terminal,checkpoint0=a3['checkpoint0']),id='first'))==receipt
            emit(destination/'receipt.json',receipt)
            for a in (a3,a4,a7):Path(a['path']).unlink()
        emit(destination/'record.json',dict(profile=PROFILE,states=states,archive=terminal['pin'],
            roles=len(allroles),stores=len(workers),flags=flags,refusals=refusals,unique_receipts=1 if candidate else 0,
            custody='one supervisor',clock='two visits, simulated next day; no elapsed-time claim' if candidate else 'one visit'))

def call_frame(a,n):
    return loads(Path(a['path']).read_bytes().splitlines()[n])
if __name__=='__main__':experiment(Path(sys.argv[2]).resolve())
