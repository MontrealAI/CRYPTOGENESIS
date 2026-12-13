"""Signed direct-link unit controls only. No EL, live beacon client or benchmark claims."""
from hashlib import sha256
import os
from pathlib import Path
import secrets
import sys

HERE=Path(__file__).resolve()
U4=HERE.parents[1]
sys.path.insert(0,str(U4))
import contract as c
import beacon
from py_ecc.bls import G2ProofOfPossession as BLS


def fixture_hash(label):
    return sha256(('U4 isolated TEST / '+label).encode()).digest()


def make_links():
    keys=[BLS.KeyGen(secrets.token_bytes(32)) for _ in range(64)]
    pub=['0x'+BLS.SkToPk(k).hex() for k in keys]
    genesis=beacon.genesis_roster(pub)
    slots={s:'0x'+fixture_hash(str(s)).hex() for s in range(32,128)}
    links=[]
    for epoch in (2,3):
        groups=beacon.committee(64,epoch,fixture_hash('mix'+str(epoch-2)))
        for slot,group in groups.items():
            def point(e):
                return dict(epoch=e,root=slots[e*32])
            data=dict(slot=slot,index=0,beacon_block_root=slots[slot],
                      source=point(epoch-1),target=point(epoch))
            msg=beacon.signed(beacon.attestation_data(data),1,genesis)
            for i in group:
                links.append(dict(i=i,data=data,signature='0x'+BLS.Sign(keys[i],msg).hex()))
    return dict(pub=pub,genesis=genesis,links=links)


def reject(fn,reason):
    try:
        fn()
    except ValueError as exc:
        c.check(str(exc)==reason,'unexpected refusal')
    else:
        raise AssertionError('accepted '+reason)


def verify(test):
    pub=test['pub']
    genesis=test['genesis']
    keys=[beacon.hexdata(x,48) for x in pub]
    c.check(len(set(keys))==len(keys)==64 and all(map(BLS.KeyValidate,keys)) and
            genesis==beacon.genesis_roster(pub),'fixture roster')
    sets={}
    messages={}
    for e in (2,3):
        groups=beacon.committee(64,e,fixture_hash('mix'+str(e-2)))
        seen=set()
        for item in test['links']:
            d=item['data']
            if d['target']['epoch']!=e:
                continue
            i=item['i']
            slot=d['slot']
            c.check(i in groups[slot] and i not in seen and d['index']==0 and
                    d['source']==dict(epoch=e-1,root='0x'+fixture_hash(str((e-1)*32)).hex()) and
                    d['target']['root']=='0x'+fixture_hash(str(e*32)).hex() and
                    d['beacon_block_root']=='0x'+fixture_hash(str(slot)).hex(),'assignment')
            msg=beacon.signed(beacon.attestation_data(d),1,genesis)
            sig=beacon.hexdata(item['signature'],96)
            c.check(BLS.Verify(keys[i],msg,sig),'signature')
            messages[e,i]=(msg,sig)
            seen.add(i)
        c.check(seen==set(range(64)),'coverage')
        sets[e-1,e]=seen
    c.check(len(test['links'])==128,'extra transcript member')
    q=beacon.quorum_path(sets,64,1,2)
    c.check(q==43,'quorum')
    minimal={pair:set(sorted(members)[:q]) for pair,members in sets.items()}
    c.check(beacon.quorum_path(minimal,64,1,2)==43,'valid boundary')
    cases=[]
    for e in (2,3):
        pair=e-1,e
        for name,reduced in [('short',minimal[pair]-{42}),('missing',set())]:
            reject(lambda:beacon.quorum_path({**minimal,pair:reduced},64,1,2),
                   'missing signed finality link '+str(e))
            cases.append(f'{name} target {e}')
        msg,sig=messages[e,0]
        c.check(not BLS.Verify(keys[1],msg,sig),'substituted role accepted')
        c.check(not BLS.Verify(keys[0],messages[5-e,0][0],sig),'substituted link accepted')
        cases.extend([f'wrong role target {e}',f'wrong epoch target {e}'])
    return dict(scope='Private TEST unit control with synthetic checkpoint roots and independent BLS signatures',
                signatures_checked=len(messages),identities=len(keys),links=len(sets),quorum=q,
                accepted_per_link=q,rejected=cases,transcript_sha256=c.pin(test),
                reader=c.sha(U4/'beacon.py'),control=c.sha(HERE),plan=c.sha(U4/'plan.json'),
                live=False,dispatch=False,capacity=False,score=False)


if __name__=='__main__':
    c.check(sys.flags.isolated and __debug__ and os.getuid()!=0 and len(sys.argv)==1,'isolated owner')
    c.pilot.dependencies()
    print(c.encode(verify(make_links())).decode())
