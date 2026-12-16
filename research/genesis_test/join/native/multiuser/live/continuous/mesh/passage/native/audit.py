"""Keyless cross-check of one synthetic TEST history before or after the wallet payment.

Only the profile, proofs, selected original receipt links, targets and first
anchor are eligible for export. Nothing is inferred from a browser or feed.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import reader as native
from proof_mirror import PARTS, cid, local, raw, require


def verify(source, height, pins_sha, target_sha):
    native.engine.keyless()
    target_name=f'target-{height}.json'
    pins=native.pinned(source/'pins.json',pins_sha)
    target=native.pinned(source/target_name,target_sha)
    require(set(pins)=={'chain','cid','height','head','pin','tip'}, 'Pin fields')
    native.validate(target,pins)
    require(target['height']==height, 'Wrong height')
    visited={}
    def fetch(key):
        data=local(source,key)
        value=json.loads(data)
        require(raw(value)==data, 'Noncanonical object')
        visited[key]=len(data)
        return value

    key=target['root']
    rows={}
    for h in range(height,0,-1):
        row=fetch(key)
        if h==height:
            profile_id=row['profile']
        native.check_chunk(row,h,profile_id)
        rows[h]=(key,row)
        key=row['previous']
    profile=fetch(profile_id)
    require(set(profile)=={'chain','genesis','policy','pin'} and profile['pin']==pins['pin']
            and profile['chain']==pins['chain'], 'Wrong profile')
    chain=native.StandardNativeLedger(profile['genesis'],native.c)
    require(native.browser_access.test_network(chain) and chain.chain_id==pins['chain'] and
            'evolution_registry' in chain.genesis,'Unexpected network')
    native.history.require_dual_family_witnesses(profile['policy'])

    # Specialised deterministic accounting oracle, independent of native execution.
    expected={'alice':[100,0],'bob':[100,0],'fees':[0,0],'sponsor':[9799,0],'recipient':[1,0]}
    def accounts():
        actual={name:[a['balance'],a['nonce']] for name,a in chain.state['accounts'].items()}
        require(actual==expected and sum(v[0] for v in actual.values())==10000, 'Account or supply divergence')
    accounts()
    entries=[]
    links=[]
    manifest=dict(schema='join-native-history-1', profile=profile_id,**{part:[] for part in PARTS})
    previous=None
    guest=owner=None
    seen=sqlite3.connect(':memory:')
    seen.execute('CREATE TABLE seen (id TEXT PRIMARY KEY)')
    try:
        for h in range(1,height+1):
            key,row=rows[h]
            seal,cp,proofs=[fetch(row[name]) for name in ('seals','checkpoints','receipts')]
            chain,previous,ids=native.advance(chain,profile,pins,previous,seal,cp,proofs,seen)
            item,=seal['native_block']['body']['transactions']
            tx=item['body']
            p=tx['payload']
            marker={}
            if h==1:
                require(tx['kind']=='advance_profile' and p['stage']=='compute','Unexpected first step')
            elif h==2:
                guest=p['account']
                owner=p['policy']
                require(tx['kind']=='sponsor_account' and tx['actor']=='sponsor' and
                        p['amount']==100 and p['fee']==14 and guest=='guest-'+native.digest(owner)[:20],
                        'Different grant')
                expected[guest]=[100,0]
                expected['sponsor']=[9685,1]
                expected['fees'][0]=14
                marker=dict(request_id=native.digest(tx))
            else:
                amount=p['amount']
                who,to=tx['actor'],p['to']
                require(tx['kind']=='transfer' and p['fee']==9 and amount>0 and
                        tx['nonce']==expected[who][1], 'Different transfer')
                if h<=515:
                    require(who=='sponsor' and to=='recipient' and amount==1,'Different growth transaction')
                else:
                    require(who==guest and to!=guest, 'Unexpected restored payment')
                    marker=dict(amount=amount,fee=p['fee'])
                expected[who][0]-=amount+9
                expected[who][1]+=1
                expected[to][0]+=amount
                expected['fees'][0]+=9
            if guest:
                require(chain.state['accounts'][guest]['policy']==owner,'Owner changed')
            accounts()
            for part in PARTS:
                manifest[part].append(row[part])
            if h in (1,2,511,512,513,515,516,height):
                root=cid(raw(manifest))
                require(local(source,root)==raw(manifest),'Changed original receipt link')
                if h==1:
                    require(root==pins['cid'],'First root mismatch')
                    visited[root]=len(raw(manifest))
                else:
                    links.append(root)
                entries.append(dict(height=h,tx=ids[0],receipt=row['receipts'],root=root,chunk=key,
                    votes=sorted(seal['native_block']['certificate']),
                    guest=list(expected[guest]) if guest else None,
                    fees=expected['fees'][0],sponsor=list(expected['sponsor']),**marker))
        require(chain.tip==target['tip'] and seen.execute('SELECT count(*) FROM seen').fetchone()==(height,),
                'Different certified target')
    finally:
        seen.close()
    require(len(visited)==height*4+2, 'Unexpected graph size')
    result=dict(scope='Keyless native TEST replay at issuance. Single synthetic history. No field or live claim.',
                height=height,chain=chain.chain_id,pins_sha256=pins_sha,target_sha256=target_sha,
                tip=chain.tip,object_count=len(visited),payload_bytes=sum(visited.values()),
                selected_original_prefixes=len(links),total=10000,markers=entries)
    return result,list(visited)+links+['pins.json',target_name]


def export(source,names,dest,pin,target):
    with ZipFile(dest,'x') as archive:
        for name in sorted(names):
            if name=='pins.json' or name.startswith('target-'):
                expected=pin if name=='pins.json' else target
                data=native.bounded(source/name)
                require(sha256(data).hexdigest()==expected, 'Changed anchor')
            else:
                data=local(source,name)
            info=ZipInfo(name)
            info.create_system=3
            info.external_attr=0o100600<<16
            archive.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=3)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('height',type=int,choices=range(2,517),metavar='HEIGHT')
    parser.add_argument('pins_sha256')
    parser.add_argument('target_sha256')
    parser.add_argument('--export',type=Path)
    a=parser.parse_args()
    report,names=verify(a.source,a.height,a.pins_sha256,a.target_sha256)
    if a.export:
        export(a.source,names,a.export,a.pins_sha256,a.target_sha256)
    print(json.dumps(report,sort_keys=True,indent=2))
