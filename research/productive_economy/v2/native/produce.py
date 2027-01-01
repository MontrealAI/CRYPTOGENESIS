"""Execute only a fresh in-memory, valueless SOVEREIGN history. Never loads a signing key."""
import hashlib, json, sys, time, resource, subprocess, os
from pathlib import Path
from cryptogenesis import ledger, wallet, sdk
from cryptogenesis.codec import digest
from cryptogenesis.submission import transaction_id
from qualification import institution_fixture as fixture
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import frontier_capture as fc, native_sdk, native_jobs, omega_assets as asset
from sovereign_compute import omega_campaign, omega_capital as capital, omega_commerce as commerce
from sovereign_compute import economic_delegation as ed
import frontier_capture_native as flywheel

HERE = Path(__file__).resolve().parent
SOURCE = 'e182f87cda44834c68e74d972fd1a9135703f575'
FLY = 'ee2d08580578eef0b6042d8393e8376df99952f6'
T = json.loads((HERE/'terms.json').read_text())
C = 'worker-0'
P = T['price_TEST']
def check(ok, reason):
    if not ok:
        raise ValueError(reason)
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def commit(tag, value):
    return digest('alpha-omega-repair-'+tag+'-v2', value)
def save(path, obj):
    with path.open('x') as out:
        json.dump(obj,out,indent=2,sort_keys=True)
        out.write('\n')
WORK=HERE.parent/'work'
def inputs():
    return {**{n:sha(HERE/n) for n in ('terms.json','produce.py','source-lock.json')},
            **{n:sha(WORK/n) for n in ('range.py','check.py')},
            'work.json':sha(WORK/'terms.json')}
def usage():
    return [time.monotonic_ns(),time.process_time_ns(),round(1e9*sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2]))]
def make(task):
    return subprocess.check_output([sys.executable,'-B','-c',
        'import range,sys;sys.stdout.buffer.write(range.build(sys.argv[1]))',task],cwd=WORK)
def examine(task,data):
    return json.loads(subprocess.check_output([sys.executable,'-B','-c',
        'import check,sys,json;print(json.dumps(check.check(sys.argv[1],sys.stdin.buffer.read())))',task],cwd=WORK,input=data,stderr=subprocess.PIPE))
def costref():
    return sha(HERE/'terms.json')
def pin(l):
    return dict(chain_id=l.chain_id,height=l.height,tip=l.tip,root=l.state_commitment())
def keyless(root, head):
    history = NativeHistory(wallet.read_json(root/'genesis.json'),head['chain_id'],seal_reader(root/'seals'))
    history.advance(head['height'],head['tip'])
    check(pin(history.ledger)==head,'checkpoint mismatch')
    return history.ledger

class Session:
    def __init__(self, root):
        self.root = root
        self.source = inputs()
        self.results = dict(reviews=[],foundation=SOURCE,flywheel=FLY,inputs=self.source,events=[],orders=[],adverse=[],capital=[])
        self.room = dict(T['cap_TEST'])
        self.held = 0
        crypto, seats, keys, g = fixture.material()
        # Set original research terms before the very first native block.
        g['name'] = 'Alpha Omega two-loss repair research v2'
        g['accounts'][C]['balance'] = 3
        g['omega_reserve']['ceiling'] = sum(a['balance'] for a in g['accounts'].values())
        omega_campaign.policies(g)['native_compute'].update(omega_commerce=commerce.PROFILE,
            **{native_jobs.BOUND_FIELD:native_jobs.BOUND_PROFILE})
        g[capital.FIELD]=capital.PROFILE
        g[ed.FIELD]=ed.PROFILE
        self.committee = SealingFixture(StandardNativeLedger(g,crypto),seats,keys)
        self.keys = keys
        self.total = sdk.native_supply(self.chain)['total']
        root.mkdir()
        (root/'seals').mkdir()
        wallet.write_json(root/'genesis.json',g)
        save(root/'plan.json',self.source)
    @property
    def chain(self):
        return self.committee.ledger
    def append(self, packet):
        self.candidate=packet
        self.committee.include(packet)
        chain = self.chain
        wallet.write_json(self.root/'seals'/f'{chain.height:08}.json',self.committee.seals.pop())
        check(sdk.native_supply(chain)['total']==self.total,'supply')
        txid = transaction_id(packet)
        body = packet['body']
        row = dict(height=chain.height,transaction=txid,actor=body['actor'],
                   action=body['payload'].get('action',body['kind']),fee=body['payload'].get('fee',0))
        if body['kind']=='compute':
            check(chain.state['compute']['receipts'][txid]['status']=='committed','unexpected revert')
        self.results['events'].append(row)
        print(chain.height,row['action'],flush=True)
        self.last = packet
        return row
    def send(self, proposal):
        actor = proposal['actor']
        payload = native_sdk.read_proposal(self.chain,actor,proposal)
        kind,data = payload['action'],payload['input']
        allowed = {*ed.ACTIONS,'job_commission','job_submit','job_review','job_accept','job_refund','job_dispute',
                   'job_settle','job_cancel','job_milestones','deploy',commerce.BUY,commerce.OFFER,capital.ACTION,'invoke'}
        check(kind in allowed and actor in self.room and 'fee_sponsor' not in payload,'out of delegated scope')
        cost = payload['fee']
        if kind == 'job_commission': cost += data['amount']
        if kind == 'job_milestones': cost += sum(j['amount'] for j in data['steps'])
        if kind == commerce.BUY: cost += data['amount']
        if kind == capital.ACTION: cost += data['successor']['amount']+data['refund_units']
        check(cost <= self.room[actor],'cumulative budget exceeded')
        check(cost+(self.held if actor==C else 0)<=self.chain.state['accounts'][actor]['balance'],'reserved liquidity')
        tx = self.chain.transaction('compute',actor,payload,valid_for=1)
        packet = ledger.envelope(tx,wallet.sign_message(self.chain.crypto,self.keys[actor],ledger.tx_message(tx)))
        row = self.append(packet)
        self.room[actor] -= cost
        return row
    def act(self,actor,kind,data):
        return self.send(native_sdk.proposal(self.chain,actor,kind,data))
    def refuse(self,label,call):
        before = pin(self.chain)
        self.candidate=None
        try: call()
        except ValueError as exc:
            check(before==pin(self.chain),'unexpected state change')
            self.results['adverse'].append(dict(at=before['height'],test=label,error=str(exc),proposal=self.candidate))
        else: raise RuntimeError('negative control accepted: '+label)
    def terms(self,i,prior):
        batch = T['milestones'][i]
        policy = dict(schema=fc.POLICY,classes=['A','B'],limits=dict(evidence_bytes=262144,verification_cpu_ms=60000),
            **{x:commit(x,[batch,self.source,prior]) for x in sorted(fc.POLICY_PINS)})
        rights = dict(schema=fc.RIGHTS,mode='public',asset=asset.asset_id(self.chain.chain_id,1),
            **{x:commit(x,[T['rights'],self.source['terms.json']]) for x in sorted(fc.RIGHTS_PINS)})
        opp = fc.opportunity_id('proof','recover',commit('work',self.source['work.json']))
        agreement = dict(schema=fc.AGREEMENT,route=fc.BOUND_ROUTE,chain_id=self.chain.chain_id,source=SOURCE,
            opportunity=opp,revision=fc.revision_id(opp,None,commit('revision',[batch,self.source,prior])),
            reward_class='FC-I' if not i else 'FC-C',milestone=batch,sponsor=C if i else 'sponsor-0',
            worker='worker-1' if i else C,reviewer=T['roles']['reviewers'][i],arbiter='arbiter',
            amount=P['successor' if i else 'initial_job'],expires=52,policy=fc.policy_id(policy),
            rights=fc.rights_id(rights),dependencies=[commit('prior',prior)] if i else [])
        return dict(agreement=agreement,policy=policy,rights=rights,prior=prior,job=fc.job_id(agreement))
    def reserve_review(self,label,job,examiner):
        who='sponsor-1'
        service='check-'+label
        terms=dict(job=service,worker=examiner,reviewer='worker-3',arbiter='reviewer-1',
                  amount=90,expires=75,spec=commit('review-duty',[self.source,job,label,examiner]))
        self.act(who,'job_commission',terms)
        return terms
    def pay_review(self,terms,source,decision,report):
        # Independent signer checks the report commitment and main Job verdict before sign-off.
        check(self.chain.state['compute']['jobs'][source]['verdict']==decision,'different signed review')
        claim=dict(job=terms['job'],spec=terms['spec'],evidence=commit('review-return',[source,decision,report]))
        self.act(terms['worker'],'job_submit',claim)
        accepted={**claim,'verdict':commit('supervise',claim)}
        self.act(terms['reviewer'],'job_review',dict(accepted,approve=True))
        self.act('sponsor-1','job_accept',accepted)
        payment=self.act(terms['worker'],'job_settle',dict(job=terms['job']))
        self.results['reviews'].append(dict(job=source,duty=terms,witness=claim,decision=decision,payment=payment))
    def produce(self,row):
        a = row['agreement']
        batch = a['milestone']
        job = row['job']
        spec = fc.agreement_id(a)
        state = self.chain.state['compute']['jobs'][job]
        check(state['spec']==spec and state['escrow']==a['amount'] and state['status']=='open','unfunded work')
        check(self.source==inputs(),'production materials changed')
        primary=self.reserve_review(batch,job,a['reviewer'])
        backup=self.reserve_review('backup',job,'arbiter') if batch=='B' else None
        check(all(self.chain.state['compute']['jobs'][duty['job']]['escrow']==90 for duty in [primary,backup] if duty),'missing review coverage')
        start = usage()
        raw=make(batch)
        (self.root/batch).mkdir()
        (self.root/batch/'repair.bin').write_bytes(raw)
        product=dict(method='double-loss',bytes=len(raw),sha256=sha(self.root/batch/'repair.bin'))
        end = usage()
        row['production'] = product
        product['elapsed_ns'],product['cpu_ns'],_ = [b-x for b,x in zip(end,start)]
        evidence = dict(schema=fc.EVIDENCE,agreement=spec,retention=None,
            artifact=commit('code',self.source['range.py']),inputs=commit('inventory',[batch,self.source['work.json']]),
            outputs=commit('outputs',[batch,product['sha256']]),
            measurements=commit('measurement',product),costs=commit('cost',costref()),adverse=commit('tested',self.source['check.py']),
            attribution=commit('builder',[a['worker'],FLY]),availability=commit('delivery',batch))
        # Public-only opening. No private disclosure or protected key.
        salt=fc.new_salt()
        eid=fc.evidence_id(a,evidence,salt)
        claim=dict(job=job,spec=spec,evidence=eid)
        if not row['prior']:
            packet=dict(schema=fc.FRONTIER_HANDOFF,stage='PRIVATE_DRAFT',sovereign_status='UNVERIFIED',
                commercial_status='UNVERIFIED',agreement=a,evidence=evidence,salt=salt,agreement_id=spec,
                entitlement_id=fc.entitlement_id(a),native_job_id=job,evidence_commitment=eid,local={},flywheel=None)
            self.refuse('wrong handoff',lambda:flywheel.prepare_handoff(self.chain,{**packet,'native_job_id':'other'}))
            self.send(flywheel.prepare_handoff(self.chain,packet))
        else:
            agent='worker-2'
            scope=dict(kind='submit',jobs=[job],spec=spec)
            grant=ed.grant(self.chain,a['worker'],agent,batch,scope,3,9,60,max_uses=1,stage_size=1,stage_limit=3)
            self.send(grant)
            identity=ed.grant_id(self.chain.chain_id,a['worker'],batch)
            row['mandate']=identity
            request=dict(job=job,evidence=eid)
            self.refuse('different Job',lambda:ed.act(self.chain,agent,identity,dict(request,job='other')))
            self.send(ed.act(self.chain,agent,identity,request))
            self.refuse('second delegated use',lambda:ed.act(self.chain,agent,identity,request))
            self.send(ed.revoke(self.chain,a['worker'],identity))
        started = usage()
        if backup:
            self.act(a['worker'],'job_dispute',dict(job=job,challenge=commit('nonresponse',claim)))
            self.refuse('displaced reviewer',lambda:self.act(a['reviewer'],'job_review',dict(claim,verdict=commit('late',claim),approve=True)))
        tests = examine(batch,raw)
        row['test_ns'] = [b-x for b,x in zip(usage(),started)]
        check(tests['status']=='PASS' and hashlib.sha256(raw).hexdigest()==product['sha256'],'review refused')
        examiner=(backup or primary)['worker']
        decision=dict(schema=fc.VERDICT,agreement=spec,evidence=eid,policy=a['policy'],review=commit('review',tests),
                      reviewer=examiner,approve=True)
        consent=dict(**claim,verdict=fc.verdict_id(a,eid,decision))
        self.refuse('creator cannot approve',lambda:self.act(a['worker'],'job_review',{**consent,'approve':True}))
        self.act(examiner,'job_review',{**consent,'approve':True})
        if backup:
            self.act(primary['worker'],'job_cancel',dict(job=primary['job']))
        self.pay_review(backup or primary,job,consent['verdict'],tests)
        self.act(a['sponsor'],'job_accept',consent)
        self.refuse('accepted escrow cannot be cancelled',lambda:self.act(a['worker'],'job_cancel',dict(job=job)))
        if batch=='C':
            self.refuse('sponsor cannot reclaim accepted principal',lambda:self.act(a['sponsor'],'job_refund',dict(job=job)))
            self.renewal()
            self.replay()
            self.reject(raw)
            check(self.chain.height>=a['expires'],'must pass acceptance window')
            self.refuse('accepted right cannot expire',lambda:self.act(a['sponsor'],'job_refund',dict(job=job)))
        pay=self.act(a['worker'] if row['prior'] else a['sponsor'],'job_settle',dict(job=job))
        self.refuse('settled Job cannot pay again',lambda:self.act(a['sponsor'],'job_settle',dict(job=job)))
        row.update(evidence=evidence,salt=salt,decision=decision,tests=tests,payment=pay)
        self.results['orders'].append(row)
        save(self.root/batch/'order.json',row)
        return dict(transaction=pay['transaction'],method=product['method'],job=job)
    def asset(self,actor,verb,**fields):
        return self.send(asset.prepare(self.chain,actor,verb,1,fields)['proposal'])
    def first(self):
        row=self.terms(0,{})
        a=row['agreement']
        row['funding']=self.send(fc.prepare(self.chain,a,'commission'))
        self.refuse('unearned proceeds',lambda:self.act(C,'job_commission',dict(job='early',worker='worker-1',
            reviewer='reviewer-2',arbiter='arbiter',amount=P['successor'],expires=60,spec=fc.agreement_id(a))))
        self.refuse('duplicate sponsored entitlement',lambda:self.send(fc.prepare(self.chain,a,'commission')))
        prior=self.produce(row)
        self.doc=dict(schema=asset.SCHEMA,type='archive-repair',version='v2',implementation=asset.artifact_commitment(WORK/'range.py'),
            rights=a['rights'],capabilities=['offline-recovery'],qualification=dict(job=row['job'],spec=fc.agreement_id(a),
            evidence=row['decision']['evidence']))
        self.results['description']=self.doc
        self.deploy=self.asset(C,'register',description=self.doc)
        return prior
    def successor(self,i,prior):
        row=self.terms(i,prior)
        buyer=T['roles']['licensees'][i-1]
        offer=self.asset(C,'quote-licence',recipient=buyer,rights=['operate'],until=90,exclusive=False,
            revocable=False,price=P['licence'],deadline=55)
        q=asset.inspect(self.chain,1,self.doc,account=buyer)['principal']['paid_quote']
        free_before=self.chain.state['accounts'][C]['balance']-self.held
        sale=self.asset(buyer,'buy-licence',quote=q)
        original=self.last
        self.asset(buyer,'operate',capability=1)
        a=row['agreement']
        terms={**{k:a[k] for k in capital.TERMS-{'spec'}},'spec':fc.agreement_id(a)}
        fees=[offer['transaction']]+([self.deploy['transaction']] if i==1 else [])
        allowance=sum(T['cost_allowance_TEST'].values())
        def propose(amount):
            return capital.prepare(self.chain,C,original,{**terms,'amount':amount},expense_receipts=fees,
                expenses_units=allowance,cost_evidence=costref(),refund_units=P['refund'],refund_reserve_units=P['refund_reserve'])
        self.refuse('overcommit proceeds',lambda:propose(P['licence']))
        self.held+=allowance+P['refund_reserve']
        row['funding']=self.send(propose(a['amount']))
        self.refuse('reuse licence receipt',lambda:propose(a['amount']))
        row['job']=capital.job_id(sale['transaction'])
        self.results['capital'].append(dict(buyer=buyer,free_before=free_before,purchase=sale,
            allocation=capital.inspect(self.chain,sale['transaction'])))
        return self.produce(row)
    def renewal(self):
        # Armed by the fixture owner's current credentials. No previously enrolled keys are imported.
        crypto=self.chain.crypto
        oldid=self.chain.state['accounts'][C]['compute_id']
        self.keys['recovery-proof']=wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
        self.keys['fresh-owner']=wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
        def sign(who,msg):
            return wallet.sign_message(crypto,self.keys[who],msg)
        for action,who,proof,version in [('set_recovery',C,'recovery-proof',1),('recover','recovery-proof','fresh-owner',2)]:
            tx=self.chain.transaction(action,C,{'policy':ledger.make_policy(self.keys[proof].values(),version)})
            self.append(ledger.envelope(tx,sign(who,ledger.tx_message(tx)),sign(proof,ledger.proof_message(tx))))
        self.keys[C]=self.keys.pop('fresh-owner')
        self.keys.pop('recovery-proof')
        self.keys['validator-4']=wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
        membership=dict(outgoing='validator-0',incoming='validator-4',policy=ledger.make_policy(self.keys['validator-4'].values()))
        self.append(fixture.govern(self.chain,self.keys,'replace_validator',membership,'validator-4'))
        self.committee.roles=tuple(sorted(self.chain.state['validators']))
        self.keys.pop('validator-0')
        view=asset.inspect(self.chain,1,self.doc,account=C)
        check(view['owner_id']==oldid and view['qualification']=='exact-settled-job','ownership changed')
        self.results['recovery']=dict(height=self.chain.height,owner=oldid,policy_version=2,seats=self.committee.roles)
    def replay(self):
        head=pin(self.chain)
        self.committee.ledger=keyless(self.root,head)
        self.refuse('lost acknowledgement retry',lambda:self.chain.prepare_block([self.last]))
        check(pin(self.chain)==head,'recovery changed head')
        self.results['restart']=head
    def reject(self,raw):
        job='deficient'
        spec=commit('reject-control',[self.source,'C'])
        s,w,r='sponsor-0','worker-1','reviewer-3'
        self.act(s,'job_commission',dict(job=job,worker=w,reviewer=r,arbiter='arbiter',spec=spec,expires=self.chain.height+8,amount=64))
        duty=self.reserve_review('D',job,r)
        data=bytes([raw[0]^1])+raw[1:]
        claim=dict(job=job,spec=spec,evidence=commit('damaged',hashlib.sha256(data).hexdigest()))
        self.act(w,'job_submit',claim)
        try:
            observed=examine('C',data)
        except subprocess.CalledProcessError as err:
            check(err.stderr.rstrip().endswith(b'ValueError: independent parity check'),'only an actual parity rejection counts')
            observed={'status':'FAIL','reason':'independent parity check'}
        check(observed['status']!='PASS','corrupt input passed')
        decision=commit('rejected',[claim,observed])
        self.act(r,'job_review',dict(claim,verdict=decision,approve=False))
        self.refuse('deficient delivery cannot settle',lambda:self.act(w,'job_settle',dict(job=job)))
        self.pay_review(duty,job,decision,observed)
        self.act(s,'job_refund',dict(job=job))
        self.refuse('duplicate refund',lambda:self.act(s,'job_refund',dict(job=job)))
        self.results['deficient']=observed
    def finish(self):
        jobs=self.chain.state['compute']['jobs']
        check(not any(j['escrow'] for j in jobs.values()),'outstanding escrow')
        check(self.source==inputs(),'source changed')
        check(len(self.results['reviews'])==4 and sum(1 for j in jobs.values() if j['status']=='refunded')==2,'review count')
        self.results.update(remaining=self.room,pin=pin(self.chain),supply=self.total,holdbacks=self.held,
            fees=sum(e['fee'] for e in self.results['events']),job_status={k:j['status'] for k,j in jobs.items()})
        save(self.root/'pin.json',pin(self.chain))
        save(self.root/'results.json',self.results)
def main(output):
    start=usage()
    trial=Session(output)
    prior=trial.first()
    prior=trial.successor(1,prior)
    trial.successor(2,prior)
    trial.finish()
    save(output/'timing.json',dict(zip(['wall_ns','cpu_ns','children_cpu_ns'],(b-a for b,a in zip(usage(),start)))))
if __name__=='__main__':
    main(Path(sys.argv[1]))
