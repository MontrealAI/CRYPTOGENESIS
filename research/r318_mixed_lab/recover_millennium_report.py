"""Rebuild only a failed documentary checkpoint, without signing or changing the chain."""
from pathlib import Path
import argparse,json
from datetime import datetime,timezone
from membership_lab import BoundLedger
from cryptogenesis import codec
from research.operational_sovereignty.engine import exercise as e
from millennium_lab_report_v2 import report_bytes, schedule
from sovereign_compute import native

def run(root,height,years):
    earlier=json.loads((root/'checkpoint-300.json').read_text())
    ledger=BoundLedger(e.read(root/'bound.json'))
    events=[];annual=[];claims=[];retirements=[];restorations=[];initial=None
    for h in range(1,height+1):
        r=e.read(root/str(h));block=r['block']; item,=block['body']['transactions'];op=item['body']
        receipt=ledger.commit(block);s=ledger.state;p=s['operating']
        assert r['receipt']==receipt and r['state_root']==ledger.state_commitment() and r['balances']=={k:a['balance'] for k,a in s['accounts'].items()}
        assert sum(r['balances'].values())+native.locked_supply(s)==10**18
        utc=p['clock'];yr=datetime.fromtimestamp(utc,tz=timezone.utc).year
        action=op.get('action',op['kind'])
        events.append(dict(height=h,utc=utc,action=action,certifiers=list(block['certificate']),tip=ledger.tip,revision=p['revision'],roster=sorted(s['validators']),recovery=p['coverage']))
        if h==8:initial=ledger.tip
        if action=='observe':annual.append(dict(year=yr,height=h,tip=ledger.tip,utc=utc))
        if action=='validatorhandoff':retirements.append(dict(year=yr,height=h,outgoing=op['data']['outgoing'],incoming=op['data']['incoming']))
        if action=='renew':restorations.append(dict(year=yr,height=h,coverage=p['coverage']))
        if action=='settle':
            ref=op['data']['claim'];q=p['claims'][ref];assert q['status']=='paid'
            claims.append(dict(year=yr,independent=len(claims)%2==0,claim=ref,payer=q['payer'],paid=q['paid']))
        if h%100==0:print('REPORT_REPLAY',h,flush=True)
    assert len(annual)==years and annual[-1]['year']==2027+years
    assert annual[:300]==earlier['annual'] and events[:earlier['height']]==earlier['events']
    assert claims[:len(earlier['claims'])]==earlier['claims'] and retirements[:len(earlier['retirements'])]==earlier['retirements']
    assert restorations[:len(earlier['restorations'])]==earlier['restorations']
    result=dict(scope='Reconstructed report from exact signed native TEST prefix; common administration and modeled UTC. Original producer report hit documentary codec item bound after certifying final block. Producer refusal list preserved only through year 300; detached verification of 400 years is separate. No actual field operation.',start=2027,end=2027+years,years=years,origin=ledger.chain_id,tip=ledger.tip,height=height,initial_payment_tip=initial,annual=annual,events=events,refusals=earlier['refusals'],first=p['first'],retired=p['retired'],recovery_generations=p['coverage']-1,validator_replacements=len(p['membershipHistory']),retired_validators=s['retired_validators'],settled_claims=sum(c['status']=='paid' for c in p['claims'].values()),claims=claims,retirements=retirements,restorations=restorations,final_supply_atoms=sum(r['balances'].values()))
    out=root/f'checkpoint-{years}.json';assert not out.exists();out.write_bytes(report_bytes(result));print('RECOVERED',out,height,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('height',type=int);p.add_argument('years',type=int);a=p.parse_args();run(a.root,a.height,a.years)
