"""Non-posting intake. Consume one lead object or a list of leads with a single finite mandate."""
import argparse,hashlib,json,re,sys
from pathlib import Path
from bound import quote

ALTS=('ordinary','reuse','human','hybrid','develop')
COSTS=('acquisition','onboarding','research','development','labour','inference','compute','energy',
       'infrastructure','review','recovery','retry','support','maintenance','capital','remedy','fees')
PROOFS=('consent','authority','control','rights','acceptance','review','appeal','funding_plan')
ROLES=('owner','buyer','provider','reviewer','arbiter','security')
def require(flag,msg):
    if not flag:raise ValueError(msg)
def amount(v):
    require(type(v) is int and v>=0,'expected nonnegative integer')
    return v
def counts(d,names):
    return [amount(d[k]) for k in names]
def ident(s):
    require(type(s) is str and re.fullmatch('[A-Za-z0-9._-]+',s),'invalid identity')
    return s
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def unique(pairs):
    m=dict(pairs)
    require(len(m)==len(pairs),'duplicate JSON field')
    return m
def distinct(items):
    return len(items)==len(set(items))
def screen(terms,pins,stream):
    # An externally retained policy hash is essential. No one obtains spending power from this program.
    require(digest(terms)==pins,'terms changed')
    require(terms['unit']=='scenario-cent' and terms['consent_only'] is True,'unsupported scope')
    price,service,call,recovery,slotmax,low,margin=counts(terms,('posted','readiness','per_call','recovery_terms','slots','success_floor_pct','minimum_gain'))
    require(min(price,service,slotmax,low,recovery)>0 and low<=100,'invalid posted terms')
    rows=stream['leads'];rows=[rows] if type(rows) is dict else rows
    require(type(rows) is list and all(type(x) is dict for x in rows),'invalid leads')
    ids=[ident(x['id']) for x in rows]
    require(distinct(ids),'duplicate lead')
    decisions={key:dict(decision='screen',reason='incomplete evidence') for key in ids}
    f=stream['funds'];cash,prior,collected,expense,held,cap,spent,slots,scale=counts(f,('cash','prior','collected','full_expense','earned_held','cap','spent','review_slots','power_floor_pct'))
    require(spent<=cap and 0<scale<=100,'invalid ceiling')
    # prior includes the subset charged against earnings. Never subtract that subset twice from one view.
    require(held<=prior,'liability partition')
    available=max(0,min(cash-prior,collected-expense-held,cap-spent))
    base=dict(schema='omega.nonposting.intake.v1',terms_sha256=pins,input_sha256=digest(stream),
              scope='conditional decision only, subject to independently verified native funding, authority, current head and acceptance',
              signed=False,orders_created=0,amount_authorized=0,unrestricted_earned_ceiling=available,
              proposed_worst_cash=0,contingency=0,planned_net=0,decisions=decisions)
    def reject_all(reason):
        for k in ids:decisions[k]=dict(decision='abstain',reason=reason)
        return base
    if not all(f[k] is True for k in ('ledger_checked','head_current','authority_checked','controls_checked','finite_term')):return reject_all('evidence or authority absent')
    if f['term']!=terms['term'] or type(f['term']) is not str:return reject_all('wrong term')
    room=min(slotmax,slots)
    if not room or not available:return reject_all('no eligible cash or independent review capacity')
    bound=quote(cash=available,held=0,liquid=100,power_floor=scale,recovery=recovery,horizon=1,
                duty=service,variable=call*room,controls=True,assent=True)
    if not bound or bound['periods']!=1:return reject_all('security or recovery underfunded')
    # Ceil separately to protect against rounding divergence on multiple calls.
    fixed=-(-service*100//scale);unit=-(-call*100//scale);buffer=bound['contingency']
    base['contingency']=buffer
    budget=available-buffer-fixed
    if budget<0:return reject_all('no service capacity')
    old=set(map(ident,f['existing_entitlements']))
    rights=[ident(row['entitlement']) for row in rows]
    receipt=[row.get('funding_reference') for row in rows]
    pool=[]
    for j,r in enumerate(rows):
        key=ids[j]
        def refuse(reason,action='decline'):decisions[key]=dict(decision=action,reason=reason)
        if r.get('voluntary') is not True:refuse('no voluntary mandate','abstain');continue
        if rights[j] in old or rights.count(rights[j])>1:refuse('overlapping entitlement');continue
        if not r.get('funding_reference'):continue
        ref=ident(receipt[j])
        if receipt.count(ref)>1:refuse('duplicate funding reference');continue
        if any(not re.fullmatch('[0-9a-f]{64}',str(r.get('evidence',{}).get(p,''))) for p in PROOFS):continue
        if r.get('terms_sha256')!=pins:refuse('wrong consent scope');continue
        if any(r.get(k) is not True for k in ('own_rights','no_circularity','fixed_review_fee','timely_appeal','quality_bound','escrow_planned','verdict_independent')):refuse('contract protection absent');continue
        roles=r['roles']
        # Board roles are illustrative economic functions. These are controller and shared-failure evidence inputs.
        if not all(distinct([ident(roles[k][field]) for k in ROLES]) for field in ('controller','domain')):
            refuse('shared control or domain');continue
        budget_buyer,value,outside=counts(r,('buyer_limit','use_value','outside_price'))
        if budget_buyer<price or price>=min(value,outside):refuse('buyer outside option or budget','abstain');continue
        options=r['alternatives']
        if set(options)!=set(ALTS):continue
        feasible=[]
        for i,name in enumerate(ALTS):
            a=options[name]
            if a.get('meets_spec') is not True or a.get('rights') is not True:continue
            require(set(a['costs'])==set(COSTS),'incomplete cost line')
            cost=sum(counts(a['costs'],COSTS))+unit
            worst=amount(a['worst_outlay'])+unit
            require(worst>=cost,'unfunded costs')
            if any(a['costs'][line]==0 for line in ('review','recovery','remedy')):continue
            gain=price*low//100-cost-amount(a['outside_return'])
            if gain>0 and gain>=margin and worst<=budget:feasible.append((name,gain,worst,i))
        if not feasible:refuse('no viable provider or method','abstain');continue
        refuse('reserved capacity has a better eligible use','abstain')
        pool.append((key,ref,feasible))
    # Exact one-term score with a single funding and review pool. Unique entitlement and funding already required.
    dp={(0,0):(0,())}
    for key,ref,offers in sorted(pool):
        for (n,used),(net,selection) in list(dp.items()):
            for method,gain,worst,i in offers:
                if n>=room or used+worst>budget:continue
                state=(n+1,used+worst)
                candidate=(net+gain,selection+((key,method,gain,worst),))
                if state not in dp or candidate[0]>dp[state][0]:dp[state]=candidate
    net,used,chosen=max((score,-spent_local,items) for (n,spent_local),(score,items) in dp.items())
    if net>fixed and net-fixed>=margin:
        base.update(proposed_worst_cash=fixed-used,planned_net=net-fixed)
        for key,method,gain,worst in chosen:
            decisions[key]=dict(decision='recommend',method=method,gain_before_readiness=gain,
                                worst_before_readiness=worst,condition='independent native funding verification required before work')
    return base
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('terms',type=Path);cli.add_argument('leads',type=Path);cli.add_argument('--terms-sha256',required=True)
    args=cli.parse_args()
    try:
        t=json.loads(args.terms.read_bytes(),object_pairs_hook=unique)
        stream=json.loads(args.leads.read_bytes(),object_pairs_hook=unique)
        out=screen(t,args.terms_sha256,stream)
    except (OSError,KeyError,TypeError,ValueError,AttributeError) as e:
        print(json.dumps(dict(decision='abstain',reason='invalid or incomplete evidence',amount_authorized=0,signed=False)))
        return 2
    print(json.dumps(out,sort_keys=True,indent=2))
    return 0
if __name__=='__main__':sys.exit(main())
