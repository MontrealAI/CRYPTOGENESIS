"""Execute only a fresh in-memory, valueless SOVEREIGN history. Never loads a signing key."""
import hashlib, json, sys, time, resource, subprocess, os
from pathlib import Path
import pack, review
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
    return digest('alpha-omega-repair-'+tag+'-v1', value)
def save(path, obj):
    with path.open('x') as out:
        json.dump(obj,out,indent=2,sort_keys=True)
        out.write('\n')
def inputs():
    return {n:sha(HERE/n) for n in ('pack.py','review.py','repair_review.py','work.json','acceptance.md',
                                         'repair-policy.md','terms.json','cycle.py','source-lock.json')}
def usage():
    return [time.monotonic_ns(),time.process_time_ns(),round(1e9*sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2]))]
def verify_delivery(folder,batch):
    files = [next((folder/batch).glob('records.*')),folder/batch/'repair.xor']
    return [json.loads(subprocess.check_output([sys.executable,'-B',str(HERE/script),batch,str(f)]))
            for f,script in zip(files,('review.py','repair_review.py'))]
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
        self.results = dict(foundation=SOURCE,flywheel=FLY,inputs=self.source,events=[],orders=[],adverse=[],capital=[])
        self.room = dict(T['cap_TEST'])
        self.held = 0
        crypto, seats, keys, g = fixture.material()
        # Set original research terms before the very first native block.
        g['name'] = 'Alpha Omega offline archive research v1'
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
        try: call()
        except ValueError as exc:
            check(before==pin(self.chain),'unexpected state change')
            self.results['adverse'].append(dict(at=before['height'],test=label,error=str(exc)))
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
            amount=P['successor' if i else 'initial_job'],expires=60,policy=fc.policy_id(policy),
            rights=fc.rights_id(rights),dependencies=[commit('prior',prior)] if i else [])
        return dict(agreement=agreement,policy=policy,rights=rights,prior=prior,job=fc.job_id(agreement))
    def produce(self,row):
        a = row['agreement']
        batch = a['milestone']
        job = row['job']
        spec = fc.agreement_id(a)
        state = self.chain.state['compute']['jobs'][job]
        check(state['spec']==spec and state['escrow']==a['amount'] and state['status']=='open','unfunded work')
        check(self.source==inputs(),'production materials changed')
        start = usage()
        product = pack.produce(batch,HERE/'public',self.root/batch,row['prior'].get('method'))
        end = usage()
        row['production'] = product
        product['elapsed_ns'],product['cpu_ns'],_ = [b-x for b,x in zip(end,start)]
        evidence = dict(schema=fc.EVIDENCE,agreement=spec,retention=None,
            artifact=commit('code',self.source['pack.py']),inputs=commit('inventory',[batch,self.source['work.json']]),
            outputs=commit('outputs',[product['attempts'][product['method']]['sha256'],product['shard']]),
            measurements=commit('measurement',product),costs=commit('cost',costref()),adverse=commit('tested',product['attempts']),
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
        tests = verify_delivery(self.root,batch)
        row['test_ns'] = [b-x for b,x in zip(usage(),started)]
        check(all(test['status']=='PASS' for test in tests),'review refused')
        check(tests[0]['sha256']==product['attempts'][product['method']]['sha256'] and tests[1]['sha256']==product['shard'],'changed delivery')
        decision=dict(schema=fc.VERDICT,agreement=spec,evidence=eid,policy=a['policy'],review=commit('review',tests),
                      reviewer=a['reviewer'],approve=True)
        consent=dict(**claim,verdict=fc.verdict_id(a,eid,decision))
        self.refuse('creator cannot approve',lambda:self.act(a['worker'],'job_review',{**consent,'approve':True}))
        self.act(a['reviewer'],'job_review',{**consent,'approve':True})
        self.act(a['sponsor'],'job_accept',consent)
        self.refuse('accepted escrow cannot be cancelled',lambda:self.act(a['worker'],'job_cancel',dict(job=job)))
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
        prior=self.produce(row)
        self.doc=dict(schema=asset.SCHEMA,type='archive-repair',version='v1',implementation=asset.artifact_commitment(HERE/'pack.py'),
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
    def adversity(self):
        s,w,r,b='sponsor-1','worker-3','reviewer-1','arbiter'
        def order(job,amount,expires):
            return dict(job=job,worker=w,reviewer=r,arbiter=b,amount=amount,expires=expires,
                        spec=commit('fault-plan',[self.source,job]))
        high=self.chain.height+32
        steps=[order('cancel',70,high),order('downstream',40,high+5)]
        self.refuse('unfunded milestone bundle',lambda:self.act(s,'job_milestones',
            {'steps':[steps[0],order('excess',20000,high+5)]}))
        self.act(s,'job_milestones',{'steps':steps})
        self.refuse('out of sequence',lambda:self.act(w,'job_submit',dict(job='downstream',spec=steps[1]['spec'],
            evidence=commit('false','no prior acceptance'))))
        h=self.chain.height
        def open_case(j,units,expires):
            terms=order(j,units,expires)
            self.act(s,'job_commission',terms)
            claim=dict(job=j,spec=terms['spec'],evidence=commit('failure',j))
            self.act(w,'job_submit',claim)
            return claim
        bad=open_case('failure',30,h+7)
        self.act(r,'job_review',dict(bad,approve=False,verdict=commit('reject','missing archive')))
        self.act(w,'job_dispute',dict(job='failure',challenge=commit('appeal','recheck')))
        self.act(b,'job_review',dict(bad,approve=False,verdict=commit('adverse','still missing')))
        self.refuse('rejected claim cannot settle',lambda:self.act(w,'job_settle',dict(job='failure')))
        h=self.chain.height
        late=open_case('withheld',25,h+5)
        self.act(r,'job_review',dict(late,approve=True,verdict=commit('simulated','positive-review-no-sale')))
        self.act(w,'job_cancel',dict(job='cancel'))
        jobs=self.chain.state['compute']['jobs']
        check(jobs['downstream']['escrow']==40 and jobs['withheld']['escrow']==25,'cancellation swept obligations')
        self.act(s,'job_refund',dict(job='downstream'))
        self.act(s,'job_refund',dict(job='failure'))
        self.act(s,'job_refund',dict(job='withheld'))
        self.refuse('refund replay',lambda:self.act(s,'job_refund',dict(job='withheld')))
    def finish(self):
        jobs=self.chain.state['compute']['jobs']
        check(not any(j['escrow'] for j in jobs.values()),'outstanding escrow')
        check(self.source==inputs(),'source changed')
        self.results.update(remaining=self.room,pin=pin(self.chain),supply=self.total,holdbacks=self.held,
            fees=sum(e['fee'] for e in self.results['events']),job_status={k:j['status'] for k,j in jobs.items()})
        save(self.root/'pin.json',pin(self.chain))
        save(self.root/'results.json',self.results)
def main(output):
    start=usage()
    trial=Session(output)
    prior=trial.first()
    trial.replay()
    prior=trial.successor(1,prior)
    trial.renewal()
    trial.successor(2,prior)
    trial.adversity()
    trial.finish()
    save(output/'timing.json',dict(zip(['wall_ns','cpu_ns','children_cpu_ns'],(b-a for b,a in zip(usage(),start)))))
if __name__=='__main__':
    main(Path(sys.argv[1]))
