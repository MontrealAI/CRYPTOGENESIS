"""Deterministic software controls only. No timed service or eligible history."""
import copy
import json
from pathlib import Path
import sys
import unittest
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import campaign as c
from scale_verify import interval, measure, model


def fixture(kind='job', arm='ethereum', delay=192, pair=1):
    spec=c.spec(25,kind,c.START[kind],pair)
    cell,=[x for x in c.pair_plan(spec) if x['arm']==arm]
    rows=list(c.offers(spec))
    for i,r in enumerate(rows):
        n={'paid':5,'refund':2}.get(r['kind'],1)
        r.update(sent_ns=r['due_ns'],included_ns=r['due_ns']+1,
                 final_ns=r['due_ns']+delay*c.NS,txs=[f'{i}-{j}' for j in range(n)],heights=[i+1]*n)
    return cell,rows


class Controls(unittest.TestCase):
    def test_hold(self):
        self.assertFalse(c.admission()['dispatch'])
        self.assertFalse(c.admission()['scoring'])

    def test_mix(self):
        cell,rows=fixture('mix')
        self.assertEqual(measure(cell,rows)['cohort'],{'payment':1280,'job':160,'refund':160})
        self.assertEqual(c.pair_plan(cell['repeat'])[0]['schedule'],cell['schedule'])

    def test_minimum_and_alternation(self):
        for k in c.KINDS:
            s=c.spec(25,k,10 if k=='mix' else 1,0)
            self.assertGreaterEqual(s['blocks'],100)
            self.assertNotEqual(c.pair_plan(s)[0]['arm'],c.pair_plan(c.spec(25,k,s['count'],1))[0]['arm'])

    def test_phase_neutral(self):
        for pair in range(8):
            cell,rows=fixture(pair=pair)
            for r in rows:
                r['final_ns']=(r['due_ns']//(64*c.NS)+3)*64*c.NS
            m=measure(cell,rows)
            self.assertEqual(m['screen'],'CLEAR')
            self.assertEqual(len(set(m['backlog_windows'])),1)
            self.assertGreater(m['after_cut'],0)

    def test_drain_cannot_rescue(self):
        cell,rows=fixture()
        for i,r in enumerate(rows):
            r['final_ns']+=i*400000000
        report=measure(cell,rows)
        self.assertEqual(report['late'],0)
        self.assertEqual(report['backlog_drain'],0)
        self.assertIn('backlog',report['reasons'])
        self.assertEqual(report['screen'],'MISS')

    def test_refund_deadline(self):
        cell,rows=fixture('refund')
        rows[-1]['final_ns']=rows[-1]['due_ns']+271*c.NS
        self.assertIn('deadline',measure(cell,rows)['reasons'])

    def test_bad_trace(self):
        for damage in ('clock','missing','reused','partial','wrong_payee','changed_seed','float','late'):
            cell,r=fixture()
            if damage=='clock': r[0]['sent_ns']-=1
            if damage=='missing': r.pop()
            if damage=='reused': r[1]['txs'][0]=r[0]['txs'][2]
            if damage=='partial': r[1]['heights'].pop()
            if damage=='wrong_payee': r[0]['to']='carol'
            if damage=='changed_seed': cell['repeat']['seed']='wrong'
            if damage=='float': r[1]['final_ns']=1.0
            if damage=='late': r[-1]['final_ns']+=999*c.NS
            with self.subTest(damage=damage),self.assertRaises(ValueError):
                measure(cell,r)

    def test_harness_limit(self):
        self.assertTrue(c.budget_check(c.spec(64,'job',320,0))['fixture_hold'])

    def test_censored(self):
        t=[(160,'PASS'),(320,'HOST HOLD')]
        self.assertEqual(c.next_load('payment',t)['state'],'LOWER BOUND')
        with self.assertRaises(ValueError): c.next_load('payment',t+[(640,'PASS')])
        with self.assertRaises(ValueError): c.next_load('payment',[(320,'PASS')])
        self.assertIsNone(c.next_load('payment',[(160,'INVALID')])['low'])

    def test_uncertainty(self):
        def sweep(limit):
            trials=[]
            while (k:=c.next_load('payment',trials)['next']) is not None:
                trials.append((k,'PASS' if k<=limit else 'OVERLOAD'))
            return trials
        for x,z in [(200,'WIN'),(100,'LOSS'),(160,'TIE'),(176,'INCONCLUSIVE')]:
            sample=[dict(sovereign=sweep(x),ethereum=sweep(160)) for _ in range(8)]
            ans=interval('payment',sample)
            self.assertEqual(ans['arithmetic_only'],z)
            self.assertFalse(ans['score_eligible'])
            with self.assertRaises(ValueError): interval('payment',sample[:7])

    def test_cost_evidence(self):
        import admission as a
        token='ab'*32
        record=dict.fromkeys(('authority','exclusive_completion','hardware','matching_limits',
                              'fallback_disabled','independent_acceptance','sovereign_review',
                              'ethereum_review','equivalence_review'),token)
        record['matrix']=a.sha256(a.REGISTER.read_bytes()).hexdigest()
        record['stages']={}
        for stage in a.STAGES:
            fields={i:dict(mode='documented_nonbillable',source_sha256=token) for i in a.ITEMS}
            record['stages'][stage]=dict(fields,begin=10,end=90,incremental_cents=0,
                automatic_paid_fallback=False,credit_draw=False,new_commitment=False)
        self.assertFalse(a.review(record,20,80)['dispatch'])
        self.assertEqual(a.review(record,20,80)['missing'],[])
        record['stages']['execution']['electricity']={}
        record['stages']['retention']['end']=70
        record['stages']['transfer']['egress'].update(mode='hard_stop',reserved=2,remaining=3,
                                                       needed=4,enforcement_sha256=token,unit='bytes')
        record['stages']['independent_replay']['credit_draw']=True
        self.assertEqual(a.review(record,20,80)['missing'],['execution.electricity','retention.validity',
                         'transfer.egress','independent_replay.terms'])

    def test_meter(self):
        from scale_verify import sample_window
        raw=[dict(ns=i*c.NS,cpu_us=500000*i,tx=2*i,writes=i,free=100-i,memory_current=i)
             for i in range(8)]
        self.assertEqual(sample_window(raw,2*c.NS,7*c.NS,[3*c.NS])['cpu_s_per_completed'],2)
        with self.assertRaises(ValueError): sample_window(raw[:2]+raw[6:],0,8*c.NS,[])

    def test_full_cost(self):
        costs=dict.fromkeys(('hardware','labor','storage','power','network'),[1,2,3])
        self.assertEqual(model(1,costs),[720,360,240])
        with self.assertRaises(ValueError): model(1,dict.fromkeys(costs,[0,0,0]))
        del costs['power']
        with self.assertRaises(ValueError): model(1,costs)


class Interim(unittest.TestCase):
    def test_clock_split(self):
        for a in c.ARMS:
            cell,rows=fixture('job',a)
            for r in rows:
                r['included_ns']=r['due_ns']+10*c.NS
            m=measure(cell,rows)
            split=m['clocks']['job']['percentiles_ns']
            self.assertEqual(split['due_to_last_inclusion']['50'],10*c.NS)
            self.assertEqual(split['last_inclusion_to_final']['50'],182*c.NS)
            self.assertEqual(split['due_to_final'],m['p_ns']['job'])
            self.assertEqual(m['clock_basis'].startswith('last_assembled'),a=='sovereign')
            rows[-1].pop('included_ns')
            with self.assertRaises(ValueError): measure(cell,rows)

    def test_last_seal(self):
        from clocks import last_seal, summarize
        t=[[1,0,9,0],[2,10,18,0]]
        self.assertEqual(last_seal(t,[[1,5],[2,13]]),13)
        for bad in ([[1,5]],[[1,5],[3,13]],[[1,12],[2,13]]):
            with self.assertRaises(ValueError): last_seal(t,bad)
        r=summarize([('job',0,1,10,20),('job',0,2,19,20)])
        self.assertEqual(r['job']['percentiles_ns']['last_inclusion_to_final']['99'],10)

    @staticmethod
    def arm_pair(plan,idx):
        batch=[]
        for i,cell in enumerate(plan):
            j=2*idx+i
            batch.append(dict(cell=cell, start_ns=2*j,end_ns=2*j+1,
                              genesis_sha256=c.ladder.pin(['genesis',j]),
                              receipt_sha256=c.ladder.pin(['receipt',j]),
                              classification='PASS' if cell['repeat']['count']<=
                              (16 if cell['arm']=='sovereign' else 18) else 'OVERLOAD'))
        return batch

    def test_early_checkpoint(self):
        from checkpoint import checkpoint
        x=checkpoint([])
        self.assertEqual(x['proposed'],json.loads((HERE/'initial.json').read_text())['initial'][0])
        trail=[]
        checks=[]
        for idx in range(20):
            step=checkpoint(trail,'job')
            self.assertFalse(step['advance_64'] or step['dispatch'] or step['score_eligible'])
            if step['state']=='ENDPOINTS REPEATED':
                break
            plans=step['proposed']
            if step['state']=='REPEAT':
                count=plans[0]['repeat']['count']
                initial=c.pair_plan(c.spec(25,'job',count,0))
                self.assertEqual(plans[0]['arm'],initial[1]['arm'])
                self.assertEqual(plans[0]['schedule'],initial[0]['schedule'])
                checks.append(count)
            trail.append(self.arm_pair(plans,idx))
        self.assertEqual(step['state'],'ENDPOINTS REPEATED')
        self.assertEqual(checks,[16,17,18,19])
        self.assertTrue(step['independent_reproduction_required'])
        trail[-1][0]['classification']='PASS'
        self.assertEqual(checkpoint(trail,'job')['state'],'INCONCLUSIVE')

    def test_stop_conditions(self):
        from checkpoint import checkpoint
        batch=self.arm_pair(checkpoint([],'job')['proposed'],0)
        for field in ('genesis_sha256','receipt_sha256','start_ns'):
            altered=copy.deepcopy(batch)
            altered[1][field]=altered[0][field]
            with self.assertRaises(ValueError): checkpoint([altered],'job')
        with self.assertRaises(ValueError): checkpoint([batch[::-1]],'job')
        batch[1]['classification']='HOST HOLD'
        self.assertEqual(checkpoint([batch],'job')['state'],'HOLD')


class Staged(unittest.TestCase):
    def test_disposable_adapter(self):
        sys.path.insert(0,str(HERE.parent/'ubuntu184/u4'))
        import study, runner
        self.assertTrue(runner.SCALE184_DIAGNOSTIC)
        with self.assertRaisesRegex(ValueError,'ZERO-COST HOLD'): runner.child(None)
        with self.assertRaisesRegex(ValueError,'ZERO-COST HOLD'): runner.execute(*([None]*7))
        self.assertEqual(study.c.BUILDS,json.loads((HERE/'registration.json').read_text())['builds'])
        for n in (25,64):
            for k in c.KINDS:
                s=c.spec(n,k,c.START[k],1)
                p=study.freeze(s,dict(proof=1,logical_cpus=1))
                self.assertEqual(study.entry(p,0)['schedule'],study.entry(p,1)['schedule'])
                self.assertEqual(study.c.offers(k,s),list(c.offers(s)))
                self.assertEqual(p['config']['topology']['committee'],25 if n==25 else 5)
                self.assertFalse(p['score_eligible'])
                altered=copy.deepcopy(p)
                altered['cells'][0]['schedule']='substituted'
                with self.assertRaises(ValueError): study.entry(altered,0)


if __name__=='__main__':
    unittest.main(verbosity=2)
