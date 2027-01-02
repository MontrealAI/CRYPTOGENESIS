"""Detached verification of R3.18 native peer round records (read-only)."""
from pathlib import Path
from tempfile import TemporaryDirectory
from base64 import b64decode,b64encode
from copy import deepcopy
import argparse,json,hashlib,subprocess
from cryptogenesis.ledger import LedgerError
from cryptogenesis.wallet import read_json
from membership_lab import BoundLedger
from cryptogenesis import ledger as L
from qualification.chained_peer import verify_seal

def need(ok,msg):
    if not ok:raise ValueError(msg)

def wire(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
def digest(domain,x):
    b=b'CRYPTOGENESIS/digest/v1\0'+domain.encode('ascii')+b'\0'+wire(x)
    return hashlib.sha384(b).hexdigest()+':'+hashlib.sha3_384(b).hexdigest()
ROUND=b'CRYPTOGENESIS/round-transcript/research/v1\0'
PACE=b'CRYPTOGENESIS/round-peer/research/v1\0'
FINAL=b'CRYPTOGENESIS/finality/v1\0'
SUITES={'ml-dsa-65','slh-dsa-sha2-128f'}
def verify_bundle(policy,bundle,msg,d):
    need(set(policy['keys'])==set(bundle)==SUITES and policy['threshold']==2,'suite mismatch')
    count=0
    for suite in sorted(SUITES):
        pub=b64decode(policy['keys'][suite],validate=True);sig=b64decode(bundle[suite],validate=True)
        (d/'pub.der').write_bytes(pub);(d/'msg').write_bytes(msg)
        def code(value):
            (d/'sig').write_bytes(value)
            return subprocess.run(['openssl','pkeyutl','-verify','-rawin','-pubin','-keyform','DER',
                '-inkey','pub.der','-in','msg','-sigfile','sig','-pkeyopt','context-string:CRYPTOGENESIS-v1'],
                cwd=d,capture_output=True).returncode
        need(code(sig)==0,'invalid original signature')
        need(code(bytes([sig[0]^1])+sig[1:])==1,'altered signature accepted')
        count+=1
    return count

def verify(root,partial=False):
    bound=read_json(root/'bound.json'); ledger=BoundLedger(bound)
    parent=bound['origin'];counter=0;results=[];mutations=0
    entries=sorted(root.glob('seal-*.json'),key=lambda p:int(p.stem.split('-')[1]))
    need(entries and len(entries)==len(list(root.glob('[0-9]*'))),'missing seals')
    with TemporaryDirectory() as temp:
        d=Path(temp)
        for h,p in enumerate(entries,1):
            roster=ledger.state['validators'];identities=tuple(sorted(roster));quorum=ledger.quorum
            s=read_json(p);a=s['anchor'];block=s['native_block'];body=block['body'];bid=digest('block',body)
            need(a==dict(chain_id=bound['origin'],epoch=body['epoch'],height=h,parent=parent,
               roster=digest('research-round-roster-v1',{'validators':roster,'retired_families':ledger.state['retired_families']})),'anchor mismatch')
            need(body['parent_hash']==parent and body['chain_id']==bound['origin'],'native chain ancestry')
            prop=s['proposal'];n=prop['round'];need(prop['kind']=='proposal' and prop['proposal']==bid and prop['validator']==identities[(h-1+n)%len(identities)],'leader')
            def packet(x,kind):
                nonlocal counter
                need(x['kind']==kind and x['validator'] in roster,'packet')
                counter+=verify_bundle(roster[x['validator']],x['signatures'],PACE+wire({**a,**{k:v for k,v in x.items() if k!='signatures'}}),d)
            packet(prop,'proposal')
            need(len(s['timeouts'])==n,'timeout progression')
            for r,packets in enumerate(s['timeouts']):
                need(len(packets)==quorum and len({q['validator'] for q in packets})==quorum,'timeout quorum')
                for q in packets:
                    need(q['round']==r,'timeout round');packet(q,'timeout')
            for label,phase in [('prevotes','prevote'),('precommits','precommit')]:
                proof=s[label];need(proof['round']==n and proof['phase']==phase and proof['proposal']==bid,'round proof')
                sigs=proof['signatures'];need(len(sigs)>=quorum and set(sigs)<=set(roster),'quorum')
                for who,signature in sigs.items():
                    counter+=verify_bundle(roster[who],signature,ROUND+wire({**a,'round':n,'phase':phase,'proposal':bid}),d)
            need(len(block['certificate'])>=quorum and set(block['certificate'])<=set(roster),'native quorum')
            for who,sig in block['certificate'].items():counter+=verify_bundle(roster[who],sig,FINAL+wire(body),d)
            before=ledger
            for label in ('anchor','phase','native-quorum'):
                altered=deepcopy(s)
                if label=='anchor':altered['anchor']['height']+=1
                elif label=='phase':altered['prevotes']['phase']='precommit'
                else:altered['native_block']['certificate'].pop(next(iter(altered['native_block']['certificate'])))
                try:verify_seal(before,altered)
                except (LedgerError,ValueError):mutations+=1
                else:raise ValueError('altered seal accepted '+label)
            ledger=verify_seal(before,s)
            saved=read_json(root/str(h))
            need(saved['block']==block and saved['state']==ledger.state and ledger.tip==bid,'detached state mismatch')
            if h==9:
                need(set(roster)=={'v1','v2','v3','v4'} and set(ledger.state['validators'])=={'v1','v2','v3','v5'},'membership transition')
                need(before.state['accounts']==ledger.state['accounts'],'property transition')
                retired=read_json(root/'retired-vote.json')
                need(retired['validator']=='v4' and retired['block_id']==digest('block',retired['body']),'retired signed vote identity')
                counter+=verify_bundle(roster['v4'],retired['signatures'],FINAL+wire(retired['body']),d)
                try:ledger.validate_vote(retired['body'],{k:v for k,v in retired.items() if k!='body'})
                except (ValueError,LedgerError):mutations+=1
                else:raise ValueError('retired key accepted')
                pin=read_json(root/'bootstrap.json')
                need(pin==dict(validator='v5',height=9,tip=bid),'incoming anchor')
            if h==10:need('v5' in block['certificate'] and 'v4' not in block['certificate'],'successor native certificate')
            parent=bid;results.append(dict(height=h,round=n,kind=body['transactions'][0]['body']['kind'],tip=bid,certifiers=sorted(block['certificate'])))
    supply=sum(x['balance'] for x in ledger.state['accounts'].values());need(supply==10**18,'conservation')
    if partial:
        need(ledger.height==10 and set(ledger.state['validators'])=={'v1','v2','v3','v5'},'partial prefix')
        return dict(origin=bound['origin'],height=10,tip=ledger.tip,results=results,openssl_original_pass=counter,openssl_one_bit_refused=counter,altered_seals_and_retired_vote_refused=mutations,supply_atoms=supply,scope='interrupted prefix only; successor certified payment, cold restart incomplete')
    report=read_json(root/'summary.json');events=report['events']
    need(ledger.height==11 and report['tip']==ledger.tip and report['origin']==bound['origin'],'report pin')
    need(all(a['tip']==b['tip'] and a['round']==b['round'] for a,b in zip(events,results,strict=True)),'local event mismatch')
    need(all(len({r['pids'][n] for r in events})==1 for n in ('v1','v2')),'incumbent continuity')
    final={x['identity']:x for x in report['final_statuses']}
    need(set(final)=={'v1','v2','v3','v5'} and all(x['height']==x['store_height']==11 and x['tip']==ledger.tip for x in final.values()),'final agreement')
    need(ledger.state['operating']['first']==ledger.state['operating']['retired']==7,'first Governor')
    need(final['v5']['initial_height']==10 and final['v5']['pid']==report['entrant_restart']['new'],'cold entrant')
    need(set(ledger.state['retired_validators'])=={'v4'},'retired identity')
    return dict(origin=bound['origin'],height=ledger.height,tip=ledger.tip,results=results,
               openssl_original_pass=counter,openssl_one_bit_refused=counter,altered_seals_refused=mutations,
               supply_atoms=supply,scope='detached historical TEST peer research replay; not operational authority')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('--partial',action='store_true');a=p.parse_args()
    print(json.dumps(verify(a.root,a.partial),indent=2))
