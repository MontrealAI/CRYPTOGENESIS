"""Independent, read-only replay of public recovery records, no signing keys."""
from pathlib import Path
import sys,json,hashlib,uuid
root=Path(__file__).resolve().parent
kit=root/'kit'
def need(ok,name):
    if not ok: raise ValueError(name)
def sha(b): return hashlib.sha256(b).hexdigest()
def pin(v): return sha(json.dumps(v,separators=(',',':'),sort_keys=True).encode())
def read(p):return json.loads(p.read_bytes())
def review(folder,mode):
    def load(name):return read(folder/(name+'.json'))
    d=load('history')
    reported=load('replay')
    summary=load('summary')
    boots=load('boots')
    runtime=load('runtime')
    local=read(kit/'runtime.json')
    for k,h in local['files'].items():
        if k.startswith(('baseline/','web/')) or k in ('service.py','guard.py'):
            need(runtime['files'].get(k)==h,k)
    for k,h in runtime['files'].items():
        if k.startswith(('baseline/','web/')) or k in ('service.py','guard.py'):
            need(local['files'][k]==h,k)
    need(mode==summary['mode'] and pin(runtime)==summary['runtime'],'runtime')
    seats=d['genesis']['validators']
    need(set(boots)==set(seats)==set(summary['bindings']) and len(seats)==4,'seats')
    if mode=='guest':
        need(all(len(v)==3 for v in boots.values()),'number of boots')
        need(len({uuid.UUID(r['boot']) for rows in boots.values() for r in rows})==12,'boot identity')
        need(len({v[0]['volume'] for v in boots.values()})==4,'disk separation')
        for rows in boots.values():
            need(all(r['volume']==rows[0]['volume'] and r['runtime']==summary['runtime'] for r in rows),'disk reuse')
    else:
        need(all(r=={'mode':'process'} for v in boots.values() for r in v),'process classification')
    if mode in ('control','host'):
        host=load('host')
        need(host['control']==(mode=='control'),'label')
        old,new=host['before'],host['after']
        need(old['machine']==new['machine'] and old['python']==new['python']==runtime['executable'],'host binding')
        need((old['boot']==new['boot'])==(mode=='control'),'boot did not change')
        need(load('queued').keys()==load('pending').keys(),'queued identities')
        for n,m in load('queued').items():
            other=load('pending')[n]
            for key in ['seat','identity','runtime','executable','height','tip','state','pending','profile']:
                need(m[key]==other[key],'restart mismatch')
    profile={k:d[k] for k in ('chain','policy','pin','genesis')}
    for stage,h in [('before',0),('pending',2),('paid',3),('settled',3),('final',4)]:
        readings=load(stage)
        need(set(readings)==set(seats),'missing seat')
        for n,m in readings.items():
            need(m['seat']==n and m['runtime']==summary['runtime'] and m['profile']==pin(profile),'profile')
            need(m['height']==h and m['executable']==runtime['executable'],'height or executable')
            need(pin(dict(runtime=m['runtime'],seat=n,profile=m['profile'],identity=m['identity']))==summary['bindings'][n],'identity')
            for k,v in m['files'].items():
                if k.startswith('kit/'):need(runtime['files'][k[4:]]==v,k)
            if h:
                s=d['checkpoints'][h-1]['statement']
                need((s['block_id'],s['state_root'])==(m['tip'],m['state']),'recovery')
            need(m['pending']==([summary['pending']] if stage=='pending' and n!='seat-d' else []),'queue')
    from qualification.unified_network import StandardCrypto,verify_certified
    from qualification.unified_rules import StandardNativeLedger
    from cryptogenesis import history,submission,browser_access
    c=StandardCrypto()
    chain=StandardNativeLedger(d['genesis'],c)
    need(chain.chain_id==d['chain']==summary['chain'] and browser_access.test_network(chain) and chain.quorum==3,'network')
    need(d['pin']==history.policy_digest(d['policy']) and d['policy']['witness_threshold']==2,'witness policy')
    history.require_dual_family_witnesses(d['policy'])
    previous=None
    seen=set()
    for h,(seal,cp,packets,row) in enumerate(zip(d['seals'],d['checkpoints'],d['receipts'],reported['rows'],strict=True),1):
        ts=cp['statement']['issued_at']
        anchor,keys=history.authenticate(d['policy'],d['pin'],cp,at_unix=ts,previous=previous,minimum_height=h,backend=c)
        if not previous: history._observes_history(keys)(chain,None)
        block=seal['native_block']
        advanced=verify_certified(chain,seal,witness_keys=keys)
        history._observes_history(keys,anchor)(advanced,block)
        receipt=chain.fork().commit(block)
        need(receipt==row['receipt'] and h==advanced.height==anchor['height'] and advanced.tip==anchor['block_id']
             and advanced.state_commitment()==anchor['state_root']==receipt['state_root'],'certificate')
        tx,=block['body']['transactions']
        tid=submission.transaction_id(tx)
        need(tid not in seen and [tid]==row['ids'],'transaction')
        seen.add(tid)
        packet=submission.browser_settlement(advanced,cp,lambda _:block['body'],tid,h,at_unix=ts)
        need(packets==[dict(packet=packet,certificate=block['certificate'])] and sorted(block['certificate'])==row['certificate'],'inclusion')
        accounts={n:[a['balance'],a['nonce']] for n,a in advanced.state['accounts'].items()}
        need(accounts==row['accounts'] and sum(a[0] for a in accounts.values())==10000,'supply')
        if h==2: owner=tx['body']['payload']['account']
        if h>=2:
            need([accounts[k][0] for k in [owner,'recipient','fees']]=={2:[100,2,23],3:[84,9,32],4:[70,14,41]}[h],'balances')
        if h>=3:
            need(tx['body']['actor']==owner and tx['body']['payload']==dict(amount=7 if h==3 else 5,to='recipient',fee=9),'payment')
            need(tid==summary['pending' if h==3 else 'fresh'],'payment id')
        previous,chain=anchor,advanced
    need(chain.height==4 and chain.tip==summary['tip']==reported['tip'],'final')
    print(mode,'PASS',folder.name,summary['fresh'],flush=True)
if __name__=='__main__':
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,'require -ISB')
    need(sha((root/'inputs.json').read_bytes())==sys.argv[1],'independent evidence pin')
    need({str(f.relative_to(root)):sha(f.read_bytes()) for f in root.rglob('*') if f.is_file() and f!=root/'inputs.json'}==read(root/'inputs.json'),'inventory')
    sys.path.insert(0,str(kit/'baseline'))
    for name in ('rotation','timeout'):review(root/name,'process')
    review(root/'control','control')
    if len(sys.argv)>2:
        need(len(sys.argv)==4 and sys.argv[2] in ('host','guest'),'explicit field mode')
        review(Path(sys.argv[3]),sys.argv[2])
