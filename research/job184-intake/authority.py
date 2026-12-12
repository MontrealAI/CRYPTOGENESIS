"""Verify original TEST public finality, actor and governance signatures at interrupted cuts.

This reader never loads signer stores. It cannot establish custody, certify a new
block, validate an unexported vote, or replace the full native state replay.
"""
import argparse
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts/scale_test'))
import useful_regression
from cryptogenesis import ledger, codec, native_federation as fed
from cryptogenesis.crypto import OpenSSLCrypto
from qualification.distributed_peer import leader

CUTS = '8c11a156f8bdac52750c03a73909322f08148ccc62ee491cdbbfec5141cb350b'
WHEEL = 'b0c62e5e9c0791b1ea22daa7c28ad1cb913c7ccd4d32648c29fc5582d9be0422'
PROVIDER = '95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab'
FAMILIES = {'ml-dsa-65','slh-dsa-sha2-128f'}


def require(test, why):
    if not test:
        raise ValueError(why)


def pin(x):
    return sha256(x).hexdigest()


def seal(backend, policy, signatures, message):
    require(policy['threshold']==2 and set(policy['keys'])==set(signatures)==FAMILIES,
            'dual policy required')
    for suite in sorted(FAMILIES):
        require(backend.verify(suite, policy['keys'][suite], signatures[suite], message),
                'signature mismatch')


def verify_group(backend, roster, approvals, message, exact):
    q = 2*len(roster)//3+1
    require(set(approvals)<=set(roster) and len(approvals)>=q and
            (not exact or len(approvals)==q),'unmatched committee or quorum')
    for role,pair in approvals.items():
        seal(backend,roster[role],pair,message)


def voters(roster, height):
    roles = sorted(roster)
    first = leader(roles,0,height)
    return [first]+[name for name in roles if name!=first][:3]


def check_chain(z, g, slot, cut, backend):
    height = cut['heights'][slot]
    conf = g[fed.FIELD]
    require(fed.rotating(g) and conf['member']['leaf']['slot']==slot and
            conf['registry']['supply']==120000 and g['native_asset']=={'symbol':'TEST','decimals':0},
            'wrong TEST member')
    genesis = tip = fed.configure(g, {}, 60000)
    roster = g['validators'].copy()
    eligible = roster.copy()
    accounts = {name:a['policy'] for name,a in g['accounts'].items()}
    nonces = Counter()
    counts = Counter()
    expected_journals = []
    objects = {}
    jobs = {}
    for h in range(1,height+1):
        row = codec.loads(zlib.decompress(z.read(f'{slot}-{h}.z')))
        block = row['block']
        b, cert = block['body'], block['certificate']
        require(row['slot']==slot and b['height']==h and b['parent_hash']==tip and
                b['chain_id']==genesis and b['epoch']==nonces['governance'], 'bad parent or epoch')
        # The outgoing roster signs the block including any rotation.
        verify_group(backend, roster, cert, ledger.block_message(b), True)
        counts['certificate_pairs'] += len(cert)
        counts['blocks'] += 1
        if h>27:
            ordered = voters(roster,h)
            require(set(ordered)==set(cert),'unexpected signer assignment')
            expected_journals.append(dict(height=h,roles=ordered))
        for t in b['transactions']:
            body = t['body']
            actor = body['actor']
            kind = body['kind']
            payload = body['payload']
            require(body['chain_id']==genesis and body['nonce']==nonces[actor] and
                    body['valid_until']>=h, 'stale transaction')
            nonces[actor]+=1
            msg = ledger.tx_message(body)
            if actor=='governance':
                require(not t['signatures'] and kind=='reconfigure_validators' and
                        body['policy_version']==b['epoch'], 'unexpected governance action')
                verify_group(backend,g['governors'],t['approvals'],msg,False)
                counts['governance_pairs']+=len(t['approvals'])
                change = payload['change']
                if change['kind']=='register_eligible_validator':
                    role=change['role']
                    require(role not in eligible,'duplicate eligible')
                    eligible[role]=change['signing_policy']
                elif change['kind']=='rotate_committee':
                    new={name:info['policy'] for name,info in change['members'].items()}
                    require(all(eligible[name]==p for name,p in new.items()),'committee mismatch')
                    roster=new
                else:
                    require(change['kind']=='commit_committee_entropy','unknown change')
            else:
                require(not t['approvals'] and body['policy_version']==accounts[actor]['version'],
                        'unexpected actor policy')
                seal(backend,accounts[actor],t['signatures'],msg)
                counts['actor_pairs']+=1
                if kind=='domain_reserve':
                    for i,out in enumerate(json.loads(payload['outputs'])):
                        key=fed.entitlement(body,i)
                        require(key not in objects,'duplicate reservation')
                        objects[key]=dict(origin=slot,owner=actor,destination=out['to'],
                                          recipient=out['recipient'],amount=out['amount'],height=h)
                elif kind.startswith('domain_'):
                    key=payload['entitlement']
                    suffix=kind.removeprefix('domain_')
                    records=objects.setdefault(key,{})
                    require(suffix not in records,'duplicate action')
                    records[suffix]=dict(actor=actor,height=h)
                elif kind=='compute':
                    x=payload['input']
                    phases=jobs.setdefault(x['job'],{})
                    require(payload['action'] not in phases, 'duplicate Job action')
                    phases[payload['action']]=dict(actor=actor,input=x,height=h)
        tip=ledger.block_id(b)
    require(tip==cut['heads'][slot],'tip mismatch')
    expected = [j for j in cut['jobs'] if j['slot']==slot]
    for j in expected:
        steps=jobs[j['id']]
        require(set(steps)=={'job_commission','job_submit'},'unexpected pending phase')
        fund,delivery=steps['job_commission'],steps['job_submit']
        require(fund['actor']==j['sponsor'] and fund['input']['amount']==j['escrow'] and
                all(fund['input'][k]==j[k] for k in ('reviewer','arbiter','worker','expires','spec'))
                and delivery['actor']==j['worker'] and delivery['input']['evidence']==j['evidence']
                and delivery['input']['spec']==j['spec'] and delivery['height']>fund['height'],
                'Job binding mismatch')
    require(set(jobs)=={j['id'] for j in expected}|{k for k,v in jobs.items() if 'job_settle' in v},
            'unreconciled Job')
    counts['job_settlements']=sum('job_settle' in v for v in jobs.values())
    counts['pending_jobs']=len(expected)
    roles={j[k] for j in expected for k in ('reviewer','sponsor','worker','arbiter')}
    if cut['outputs']:
        roles.add('alice')
    signers={name:pin(codec.canonical(accounts[name])) for name in sorted(roles)}
    record=dict(slot=slot,chain_id=genesis,height=height,head=tip,counts=dict(counts),
                actor_policy_sha256=signers,
                roster_policy_sha256={r:pin(codec.canonical(p)) for r,p in sorted(roster.items())},
                certified_job_journal_assignments=expected_journals)
    if height==41:
        record['h42_expected_round_zero_only']=voters(roster,42)
        record['h42_journal_evidence_available']=False
    return record,objects


def verify(path, cut, backend):
    require(pin(path.read_bytes())==cut['archive']['sha256'],'wrong original history')
    with ZipFile(path) as z:
        names={'order.json','geneses.json'}|{f'{s}-{i}.z' for s,h in enumerate(cut['heights'])
                                             for i in range(1,h+1)}
        require(len(z.namelist())==len(names) and set(z.namelist())==names and z.testzip() is None,
                'unexpected contents')
        g=json.loads(z.read('geneses.json'))
        require(len(g)==2 and g[0][fed.FIELD]['registry']==g[1][fed.FIELD]['registry'],'wrong registry')
        chains,records=zip(*(check_chain(z,g[s],s,cut,backend) for s in (0,1)))
    open_ids=set()
    transit=0
    for s,src in enumerate(records):
        for k,res in src.items():
            if 'origin' not in res:
                continue
            dst=records[1-s].get(k,{})
            require(res['destination']==1-s and set(dst) in (set(),{'claim'},{'cancel'}),'decision')
            if dst:
                require(next(iter(dst.values()))['actor']==res['recipient'],'wrong decision actor')
            if 'settle' in res or 'refund' in res:
                action='settle' if 'settle' in res else 'refund'
                require(('settle' in res)!=('refund' in res) and
                        ('claim' if action=='settle' else 'cancel') in dst and
                        res[action]['actor']==res['owner'],'closure mismatch')
                continue
            o,=[x for x in cut['outputs'] if x['id']==k]
            status='claimed' if 'claim' in dst else 'cancelled' if dst else 'pending'
            require(all(o[t]==res[t] for t in ('origin','owner','recipient','amount','destination'))
                    and o['decision']==status,'reservation binding mismatch')
            open_ids.add(k)
            transit+=0 if status=='claimed' else res['amount']
    require(open_ids=={o['id'] for o in cut['outputs']} and transit==cut['totals']['in_transit'],
            'transit mismatch')
    return dict(archive=cut['archive'],chains=chains,escrow=sum(j['escrow'] for j in cut['jobs']),
                transit=transit,authorizes_restart=False,
                complete_journal_continuity=False,verified_new_settlements=0)


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('wheel',type=Path)
    cli.add_argument('histories',type=Path)
    args=cli.parse_args()
    with redirect_stdout(sys.stderr):
        useful_regression.check(args.wheel,WHEEL)
    require(pin(Path(os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO']).read_bytes())==PROVIDER,'provider')
    raw=(ROOT/'research/job184-followup/cuts.json').read_bytes()
    require(pin(raw)==CUTS, 'wrong prior audit')
    backend=OpenSSLCrypto()
    results=[verify(args.histories/c['archive']['name'],c,backend) for c in json.loads(raw)]
    count=Counter()
    for r in results:
        for chain in r['chains']:
            count.update(chain['counts'])
    checked=sum(v for k,v in count.items() if k.endswith('_pairs'))
    print(json.dumps(dict(scope='Original TEST public certificate and authority records only',
        wheel=WHEEL,provider=PROVIDER,prior_cut_sha256=CUTS,results=results,
        totals=dict(count),signatures_by_suite={suite:checked for suite in FAMILIES},
        signer_access=False,full_state_reexecution=False),indent=2,sort_keys=True))


if __name__=='__main__':
    main()
