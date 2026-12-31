"""Detached double-entry reconstruction. Reads original packet bytes. No signer, ledger engine or study code."""
from pathlib import Path
from collections import Counter, defaultdict
from base64 import b32encode
import gzip,hashlib,json,zipfile,argparse,statistics
if not __debug__:raise SystemExit('Use Python with assertions enabled')
HERE=Path(__file__).resolve().parent
PIN={42:'6a33879eeb190b6b80e3ce59b5d631a5fb2a36619271b4f311796c5ef5e9e8b2',56:'fc7c02a96d6762dce45b0320c54f0face21a83ba99a76710d84547fc9b00d2ef'}
def sha(b):return hashlib.sha256(b).hexdigest()
def j(x):return json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()
def commitment(kind,x):
 msg=b'CRYPTOGENESIS/digest/v1\0'+kind.encode()+b'\0'+j(x)
 return hashlib.sha384(msg).hexdigest()+':'+hashlib.sha3_384(msg).hexdigest()
def account(root,n):
 run=root/'run'
 if not run.is_dir() and n==56: run=zipfile.Path(root/'Native-TEST-56.zip')/'run'
 ref='reconciled.json' if n==42 else 'accounting.json'
 def read(p):return json.loads(p.read_bytes())
 assert sha((run/'pin.json').read_bytes())==PIN[n]
 source=read(run/'genesis.json')
 balances={k:v['balance'] for k,v in source['accounts'].items()}
 rank=sorted(balances)
 supply=sum(balances.values());assert supply==240547
 tip=origin=commitment('genesis',source)
 jobs={};proceeds={};grants={};reserved=Counter();spent=Counter();holds=Counter()
 events=[];receipts={};seen=set();uses=set();ids=[];totals=Counter()
 charged={};dispositions=[];nonces=Counter()
 quote=None;versions=[]
 for t in range(1,n+1):
  seal=read(run/'seals'/('%08d.json'%t))
  h=seal['native_block']['body']
  assert h['chain_id']==origin and h['parent_hash']==tip and h['height']==t
  tip=commitment('block',h)
  tx,=h['transactions'];tid=sha(j(tx))
  assert tid not in seen
  seen.add(tid);ids.append(tid)
  m=tx['body'];a=m['actor'];p=m['payload'];op=p.get('action',m['kind']);v=p.get('input',p)
  assert m['chain_id']==origin and m['valid_until']>=t
  assert m['nonce']==nonces[a],(t,a,nonces[a]);nonces[a]+=1
  old=balances.copy()
  def debit(name,x):
   assert x>=0
   spent[name]+=x;balances[name]-=x
  def transfer(debtor,creditor,x):
   debit(debtor,x);balances[creditor]+=x
  def open_job(data):
   ident=data['job'];amt=data['amount']
   assert ident not in jobs and amt>0 and len({a,data['reviewer'],data['worker'],data['arbiter']})==4
   debit(a,amt);reserved[ident]=amt;totals['reserved']+=amt
   jobs[ident]=dict(sponsor=a,amount=amt,worker=data['worker'],reviewer=data['reviewer'],arbiter=data['arbiter'],spec=data['spec'],
                    opened=t,expires=data['expires'],status='open')
  fee=p.get('fee',0);totals['fees']+=fee
  if fee:transfer(a,'collector',fee)
  charged[tid]=(a,op,fee)
  if op=='job_commission':open_job(v)
  elif op=='job_milestones':
   for step in v['steps']:open_job(step)
  elif op=='omega_quote_licence':
   assert quote is None;quote=(a,v)
  elif op=='omega_buy_licence':
   seller=rank[v['seller']-1];assert quote[0]==seller and rank[v['buyer']-1]==a
   assert all(v[k]==x for k,x in quote[1].items())
   proceeds[tid]=(t,a,seller,v['amount'],balances[seller]-holds[seller])
   transfer(a,seller,v['amount']);totals['licence_sales']+=v['amount'];quote=None
  elif op=='capital_reinvest':
   src=v['purchase'];b,buyer,owner,price,prior=proceeds.pop(src)
   assert a==owner and b<t
   costs=v['expense_receipts'];assert not uses.intersection(costs) and len(costs)==len(set(costs))
   uses.update(costs)
   assert all(charged[c][0]==owner and charged[c][1] in ('omega_quote_licence','deploy') for c in costs)
   amt=v['successor']['amount'];refund=v['refund_units']
   terms=v['expenses_units']+v['refund_reserve_units']
   allocated=amt+terms+refund+fee+sum(charged[c][2] for c in costs)
   assert price>=allocated and prior<amt
   transfer(a,buyer,refund);holds[a]+=terms
   totals.update(committed_from_sales=amt,buyer_refunds=refund,declared_expenses=v['expenses_units'],declared_reserve=v['refund_reserve_units'])
   successor='capital.'+b32encode(bytes.fromhex(src)).decode().lower().rstrip('=')
   open_job(v['successor']|{'job':successor})
   dispositions.append(dict(sale=b,allocation=t,prior_free=prior,price=price,principal=amt,remaining_after_stated_costs_and_holds=price-allocated))
  elif op=='economic_grant':
   assert v['grant'] not in grants and v['scope']['kind']=='submit' and v['max_uses']==1
   job,=v['scope']['jobs'];assert a==jobs[job]['worker'] and v['scope']['spec']==jobs[job]['spec']
   grants[v['grant']]=dict(agent=v['agent'],owner=a,job=job,limit=v['limit'],spent=fee,uses=0,revoked=False)
  elif op=='economic_revoke':
   z=grants[v['grant']];assert a==z['owner'] and z['uses']==1 and not z['revoked']
   z['spent']+=fee;z['revoked']=True
   assert z['spent']==z['limit']==9
  elif op in ('economic_act','job_submit'):
   req=v
   if op=='economic_act':
    z=grants[v['grant']];req=v['request']
    assert not z['revoked'] and z['agent']==a and z['uses']==0 and z['job']==req['job']
    z['uses']+=1;z['spent']+=fee
   w=jobs[req['job']]
   if op=='job_submit':assert w['worker']==a and req['spec']==w['spec']
   assert w['status']=='open'
   w.update(status='submitted',evidence=req['evidence'],submitted=t)
  elif op=='job_dispute':
   w=jobs[v['job']];assert a==w['worker'] and w['status'] in ('rejected','submitted')
   w.update(status='disputed',disputed=t)
  elif op=='job_review':
   w=jobs[v['job']];assert w['status'] in ('submitted','disputed')
   assert a==w['arbiter' if w['status']=='disputed' else 'reviewer']
   assert v['spec']==w['spec'] and v['evidence']==w['evidence']
   w.update(status='approved' if v['approve'] else 'rejected',verdict=v['verdict'],reviewed=t,assessor=a)
  elif op=='job_accept':
   w=jobs[v['job']];assert a==w['sponsor'] and w['status']=='approved'
   assert all(v[k]==w[k] for k in ('spec','evidence','verdict'));w.update(status='accepted',accepted=t)
  elif op in ('job_cancel','job_refund','job_settle'):
   k=v['job'];w=jobs[k];amt=reserved.pop(k)
   assert amt==w['amount'] and 'closed' not in w
   if op=='job_settle':
    assert w['status']=='accepted'
    recipient=w['worker'];state='settled';totals['settled']+=amt
   else:
    assert w['status']!='accepted'
    if op=='job_cancel':assert a==w['worker'] and w['status']=='open'
    if op=='job_refund':assert a==w['sponsor'] and (w['status']=='rejected' or t>w['expires'] or k=='downstream' and jobs['cancel']['status']=='refunded')
    recipient=w['sponsor'];state='refunded';totals['job_refunds']+=amt
   balances[recipient]+=amt
   w.update(status=state,closed=t)
   receipts[k]=dict(height=t,transaction=tid,amount=amt,status=state,recipient=recipient)
  elif op in ('recover','set_recovery','replace_validator'):versions.append((t,op))
  elif op=='invoke':assert v['value']==0
  else:assert op=='deploy',op
  assert all(x>=holds[key] for key,x in balances.items()) and sum(balances.values())+sum(reserved.values())==supply
  delta={k:v-old[k] for k,v in balances.items() if v!=old[k]}
  events.append(dict(height=t,deltas=delta,outstanding=sum(reserved.values()),conditional_holds=dict(holds),account_total=sum(balances.values()),cumulative_fees=totals['fees'],tip=tip,root=h['state_root']))
 assert not proceeds and not reserved and totals['reserved']==totals['settled']+totals['job_refunds']
 pin=read(run/'pin.json')
 assert pin==dict(chain_id=origin,tip=tip,height=n,root=events[-1]['root'])
 # Compare only after complete reconstruction.
 report=read(root/ref);producer=read(run/'results.json');terms=read(root/'terms.json')
 for row,expected,tid in zip(events,report['heights'],ids,strict=True):
  assert all(expected[key]==x for key,x in row.items()),row['height']
  assert expected['transactions'][0]['id']==tid
 assert dict(totals)==report['totals'] and balances==report['final'] and dict(spent)==report['gross_budget_used']
 assert {k:v-spent[k] for k,v in terms['cap_TEST'].items()}==producer['remaining']==report['remaining_budget']
 assert producer['job_status']=={k:v['status'] for k,v in jobs.items()}
 assert all(v['uses']==1 and v['revoked'] for v in grants.values()) and len(grants)==2
 for item in producer['orders']:
  r=receipts[item['job']]
  assert r['status']=='settled' and item['payment']['transaction']==r['transaction'] and item['agreement']['amount']==r['amount']
 negatives=producer['adverse']
 assert all(0<=x['at']<=n and x['error'] and x['test'] for x in negatives)
 if n==56:
  for lab,k in [('A','check-A'),('B','check-backup'),('C','check-C'),('D','check-D')]:
   name=next(x['job'] for x in producer['orders'] if x['agreement']['milestone']==lab) if lab!='D' else 'deficient'
   w=jobs[name];review=jobs[k]
   assert review['opened']<w['submitted']<w['reviewed']<review['closed']<w['closed']
   assert review['worker']==w['assessor'] and review['amount']==90 and review['status']=='settled'
  assert jobs['check-B']['status']=='refunded' and jobs['deficient']['status']=='refunded'
  assert max(h for h,op in versions)<jobs[producer['orders'][2]['job']]['closed']
  assert jobs[producer['orders'][2]['job']]['accepted']<versions[0][0] and jobs[producer['orders'][2]['job']]['expires']<56
  marked={x['proposal']:x for x in report['native_refusals']}
  for neg in negatives:
   if neg.get('proposal'):
    proposed=sha(j(neg['proposal']));assert proposed not in seen
    c=marked.pop(proposed);assert c['height']==neg['at'] and c['case']==neg['test']
  assert set(marked)=={ids[45]} and marked[ids[45]]['case']=='lost acknowledgement retry'
 else:
  assert jobs['withheld']['status']=='refunded' and jobs['failure']['status']=='refunded'
  assert jobs['downstream']['amount']==40 and jobs['cancel']['closed']+1==jobs['downstream']['closed']
 return dict(height=n,checkpoint_sha256=PIN[n],origin=origin,financial_reconstruction='PASS',unique_committed_ids=len(ids),supply=supply,
        totals=dict(totals),balances_sha256=sha(j(balances)),accounting_sha256=sha((root/ref).read_bytes()),
        deliveries=[receipts[x['job']] for x in producer['orders']],other_resolutions={k:v for k,v in receipts.items() if not k.startswith(('@fc.','capital.'))},
        sales=dispositions,controller_and_refusal_cases=len(negatives),proposal_specific_refusals=len(report.get('native_refusals',[])),
        owner_and_validator_changes=versions,terminal_escrow=events[-1]['outstanding'],seller_cash=balances['worker-0'],seller_after_holds=balances['worker-0']-holds['worker-0'])

def cash_review(root):
 """Take dispatch as given. Rebuild sale, costs and liquidity on maturity dates only."""
 def read(file):
  with gzip.open(root/(file+'.ndjson.gz')) as f:
   for line in f:
    item=json.loads(line)
    if item['id'].startswith('screentest/'):yield item
 design={r['id']:r for r in read('fresh')}
 peers=defaultdict(dict)
 for r in read('screen'):
  if r['channel']=='screen' and r['policy'] in ('ordinary','greedy','abstain','veto'):
   peers[r['id']][r['policy']]=r
 assert len(design)==96 and peers.keys()==design.keys()
 all_paths={};abort=Counter();cash_groups=Counter();profit_groups=Counter();changes=Counter();tot=Counter()
 for key,d in design.items():
  obs=peers[key]['ordinary'];rows=obs['ledger'];group=key.split('/')[1]
  inwards=Counter();cost=Counter();allocated=Counter();rev=Counter();used=set()
  for t,b in enumerate(rows):
   if b['entered']:cost[t]+=320 if not t else 20
   if b['chosen']:cost[t]+=120*d['terms'][t]['fx']
   assert b['mode']=='ordinary'
  assert len(rows)==8 and obs['investment']==0
  for o in obs['orders']:
   t=o['t'];idx=o['j'];term=d['terms'][t];x=term['offers'][idx]
   assert (t,idx) not in used and idx in rows[t]['chosen']
   used.add((t,idx));p=x['price'];allocated[t]+=p
   refused=x['missing'] and not x['replacement']
   appeal=not (refused or x['defective']) and x['withheld']
   full=1180+125*x['x']+20*term['fx']+term['acquisition']+300*x['retry']+350*x['missing']+600*appeal
   cost[t]+=full;assert full==o['cost']
   if refused or (appeal and not x['decided']):bucket='protected'
   elif x['defective']:bucket='refunded'
   else:
    bucket='earned';inwards[t+x['lag']]+=p;rev['accepted']+=1
   assert o[bucket]==p and sum(o[k] for k in ('protected','refunded','earned'))==p
   rev[bucket]+=p;rev['starts']+=1
  assert len(used)==sum(len(b['chosen']) for b in rows)
  assert sum(allocated.values())==sum(rev[k] for k in ('protected','refunded','earned'))
  for t in range(8):
   balance=d['opening']+sum(inwards[u]-cost[u] for u in range(t+1))
   assert balance==rows[t]['closing'] and balance>=d['prior']
  rev['collected']=balance-d['opening']+sum(cost.values())
  rev['receivable']=sum(v for t,v in inwards.items() if t>=8)
  rev['expense']=sum(cost.values())
  rev['profit']=sum(inwards.values())-rev['expense']
  for name in ('starts','accepted','earned','collected','expense','profit','receivable'):assert rev[name]==obs[name]
  assert rev['protected']==obs['locked'] and rev['refunded']==obs['refund']
  rev['cash_gain']=balance-d['opening'];cash_groups[group]+=rev['cash_gain'];profit_groups[group]+=rev['profit'];tot.update(rev)
  all_paths[key]=rev['cash_gain']
  assert peers[key]['abstain']['profit']==0
  for name in ('greedy','veto'):
   other=peers[key][name]
   changes[name+'_paths_changed']+=int([b['chosen'] for b in rows]!=[b['chosen'] for b in other['ledger']])
   changes[name+'_profit_delta_vs_exact']+=other['profit']-rev['profit']
   changes[name+'_cash_delta_vs_exact']+=other['closing']-obs['closing']
 assert tot['profit']==tot['cash_gain']+tot['receivable']
 return dict(scope='Fixed assignments. Synthetic CAD cents. No dispatch after perturbation. Eight equal-weight environments, twelve paths each.',
             inputs={f:sha((root/f).read_bytes()) for f in ('fresh.ndjson.gz','screen.ndjson.gz')},paths=len(all_paths),sums=dict(tot),
             cash_positive_paths=sum(v>0 for v in all_paths.values()),cash_median_cents=statistics.median(all_paths.values()),
             cash_by_environment=dict(cash_groups),accrual_by_environment=dict(profit_groups),policy_differences=dict(changes),
             cash_gain_leave_one_environment_out={k:tot['cash_gain']-v for k,v in cash_groups.items()},
             cash_if_extra_cent_per_start=tot['cash_gain']-tot['starts'],
             accrual_if_all_receivables_lost=tot['profit']-tot['receivable'],
             uncovered_cents_per_start_to_exhaust_accrual=[tot['profit'],tot['starts']])

HANDOFF='eb03a7cbaf714aca28994376842d3295d764b23e7310fc80c25af78c73fa7945'
def crosscheck(first,second,economy):
 histories=[account(first,42),account(second,56)]
 a,b=histories
 assert a['origin']!=b['origin'] and a['seller_after_holds']==b['seller_after_holds']==5330
 assert {i['transaction'] for i in a['deliveries']}.isdisjoint(i['transaction'] for i in b['deliveries'])
 assert all(r['prior_free']<r['principal']==3500 for h in histories for r in h['sales'])
 s=cash_review(economy)
 assert s['cash_if_extra_cent_per_start']<0<s['sums']['cash_gain']
 assert s['policy_differences']['greedy_paths_changed']==0
 hand=(HERE/'handoff.json').read_bytes()
 assert sha(hand)==HANDOFF
 package=json.loads(hand)
 for horizon in ('century','millennium'):
  f=package[horizon]['fast']
  assert f['net']==f['collections']-f['opex']-f['capex']==f['alphaNet']+f['participants']+f['ecosystem']
 assert package['century']['fast']['series_sha256']==package['millennium']['fast_century_prefix_sha256']
 st=(economy/'strategy.json').read_bytes()
 moves=json.loads(st)['effort']['30']
 deviation=max(x['coalition_gain'] for x in moves)
 assert deviation==620
 register={
  'PASS':[
   'Every committed account delta, account total, job balance, hold, remaining budget, transaction ID and fee reconciles independently in both fixtures.',
   'The second origin pays four reports including a rejection. The unused appointment returns 90. H43 acceptance survives credential change, validator replacement and expiry until H56.',
   'Ordinary screened assignments reconcile at maturity. Greedy selects exactly the same work on all 96 paths.',
   'The source handoff preserves cumulative and annual denominators and overlapping horizons.'],
  'FAIL':[
   'Universal sponsor hold-up protection. The first history returns the withheld order before sponsor acceptance.',
   'Coalition immunity. At the modeled 30% detection level the service and review pair can gain 620 Canadian cents.',
   'Robust positive cash generation. Even one cent of omitted cost per start erases the aggregate cash gain with assignments held fixed.'],
  'HOLD':[
   'Independent beneficial controllers and adjudication, customer assent, legal title and standing terms remain unestablished.',
   'The positive model assumes an enforceable appeal path beyond the demonstrated service flow. Its automatic protection cannot be imported from a separate TOKENOGENESIS experiment.',
   'Measured cost, repeat demand, qualified field throughput, sustainable security funding, secure custody and operational parity remain open.'],
  'NOT RUN':['Commercial collection, external buyer trial, production launch, active network changes and live financial operation.']}
 return dict(scope='Separate internal readback. No native VM or study imports. Commitments and double entry checked directly. Signature validation, full state transitions and refusal execution belong to the respective native replay tools. All TEST amounts are valueless.',
        histories=histories,screen=s,qualification=register,handoff_sha256=HANDOFF,strategy_sha256=sha(st),
        model_to_execution=[
         dict(model='Prefunded term and security cover',observed='Orders and five review mandates prefund principal. Fees move to a collector.',gap='No live validator service budget or demonstrated security cost recovery.'),
         dict(model='Funded reviewer replacement',observed='B uses a pre-funded backup and the original reviewer cancels. D pays the negative report.',gap='Counterreview and sponsor acceptance are required. No unconditional retainer or proven independence.'),
         dict(model='Appeal on sponsor refusal',observed='Worker appeal resolves a missing reviewer. Accepted principal survives expiry.',gap='No independent payment over a silent sponsor before acceptance. The screened veto alternative loses '+str(-s['policy_differences']['veto_cash_delta_vs_exact'])+' Canadian cents of aggregate cash relative to the modeled protected case.'),
         dict(model='Reinvest only collected free surplus',observed='Each licence proceeds reference funds one successor. Liquidity before each sale was below principal.',gap='The two allowances remain conditional in the account. No proof of full external costs, rights or investment return.'),
         dict(model='Equivalent, payable useful outcomes',observed='Three settlements per origin with separate transaction identifiers.',gap='Under common control no sale proves private demand. Never pool TEST, synthetic CAD or long-horizon USD.')])

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--first',type=Path,default=HERE.parent.parent/'product')
 p.add_argument('--second',type=Path,default=HERE.parent/'native')
 p.add_argument('--economy',type=Path,default=HERE.parent/'economy')
 p.add_argument('--write',action='store_true')
 a=p.parse_args()
 result=crosscheck(a.first,a.second,a.economy)
 output=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
 target=HERE/'readback.json'
 if a.write:target.write_bytes(output)
 assert target.read_bytes()==output
 print('PASS • detached financial readback of 42 + 56 TEST heights, 96 screened paths and scope register',sha(output))
