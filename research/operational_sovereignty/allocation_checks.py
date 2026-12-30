"""Recovery and separate spending paths for the five TEST allocations.

Generate only in an empty, isolated workspace. The script does not use
existing wallets. Verification requires an authenticated checkpoint.
"""
import argparse
import json
from pathlib import Path
if __package__:
    from .engine.exercise import Trial, add, check, manifest, mandate, order, pay, terms, m, read, replay
else:
    from omega315.exercise import Trial, add, check, manifest, mandate, order, pay, terms, m, read, replay


def experiment(folder, edition):
    t = Trial(folder, edition, m.PROFILES[0])
    for n in range(1,6):
        add(t,n,ready=n==4)
    for payer in m.PURPOSE:
        g = terms('first-'+payer,payer,until=70,split=True)
        t.no('different purpose '+payer,'mandate',dict(mandate(g),purpose='unrelated'),reason='INVALID_MANDATE')
        t.do('mandate',mandate(g))
        t.no('missing dedicated policy '+payer,'authorize',g,omit=[payer],reason='MISSING_OR_UNEXPECTED')
        t.do('authorize',g)
        t.do('earn',order(g,payer))
        pay(t,payer)
        check(m.coverage(t.pd,payer)==174,'reserve uncovered')
    current={n:m.next_effect(t.pd['claims'][n]) for n in m.PURPOSE}
    for d in current.values():
        t.no('insufficient support is not loss','discharge',d,omit=['gov1'],reason='QUORUM_MISSING')
    elapsed=t.recover('joint')
    t.restart()
    for n,d in current.items():
        check(m.coverage(t.pd,n)==65,'outstanding obligation changed')
        t.no('replaced approval '+n,'settle',d,reason='FRESH_DISPOSITION_REQUIRED')
        t.no('substitute payer '+n,'discharge',d,omit=[n],extra=['personal'],reason='MISSING_OR_UNEXPECTED')
        t.no('interested vote '+n,'discharge',d,omit=['gov1'],extra=['gov4'],reason='CONFLICT')
        t.no('changed beneficiary '+n,'discharge',dict(d,recipient='personal'),reason='EFFECT_MISMATCH')
        t.do('discharge',d)
        check(m.coverage(t.pd,n)==0,'unexpected balance held')
        t.no('duplicate discharge '+n,'discharge',d,reason='NOT_DUE')
    own=dict(ref='own',amount=100,fee=9,recipient='provider')
    t.no('office is not ownership','owner',own,omit=['personal'],extra=['founder'],reason='MISSING_OR_UNEXPECTED')
    t.do('owner',own)
    t.no('owner replay','owner',own,reason='DUPLICATE_OR_FROZEN')
    t.finish(dict(joint=elapsed))
    p=dict(origin=t.origin,tip=t.ledger.tip,height=t.ledger.height)
    (folder/'checkpoint.json').write_text(json.dumps(p,indent=2)+'\n')
    return p


def verify(folder, edition, p):
    chain=replay(folder,edition,m.PROFILES[0],p['origin'],p['height'],p['tip'])
    final=chain.state
    pd=final['operating']
    check(len(pd['effects'])==8 and len(pd['claims'])==4 and len(pd['payments'])==1,'unexpected effects')
    check(pd['coverage']==2 and not pd['frozen'] and pd['history']==['joint'],'coverage')
    original=read(folder/'origin')['instrument']['genesis']['accounts']
    rows={}
    for n in m.PAYERS:
        account=final['accounts'][n]
        check(original[n]['policy']['version']==1 and account['policy']['version']==2,'policy generation')
        check(original[n]['balance']-account['balance']==109,'wrong payer')
        rows[n]=dict(remaining=str(account['balance']),debit=109,owner_generation=2)
        if n in m.PURPOSE:
            c=pd['claims'][n]
            check(c['settled']==[n+':1',n+':2'] and c['status']=='paid' and
                  c['payer']==n and c['order']['purpose']==m.PURPOSE[n] and not m.coverage(pd,n),'debt')
            rows[n]['effects']=c['settled']
        else:
            check(pd['payments']['own']['data']['amount']==100,'personal payment')
    check(final['accounts']['provider']['balance']==500 and final['accounts']['fees']['balance']==45 and
          sum(a['balance'] for a in final['accounts'].values())==10**18,'accounting')
    return dict(**p,edition=edition,allocations=rows,total_debits=545,total_fees=45,
                authority=False,scope='isolated policy checks, single administration')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('directory',type=Path)
    ap.add_argument('manifest',type=Path)
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--generate',action='store_true')
    mode.add_argument('--checkpoint',type=Path)
    args=ap.parse_args()
    ed=manifest(args.manifest)
    pin=experiment(args.directory,ed) if args.generate else read(args.checkpoint)
    print(json.dumps(verify(args.directory,ed,pin),indent=2))
