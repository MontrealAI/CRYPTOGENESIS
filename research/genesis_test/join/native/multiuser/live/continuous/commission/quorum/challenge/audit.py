"""Rebuild one TEST proof graph, then independently replay it with the signer disabled."""
import argparse
from contextlib import closing
import json
import lzma
import os
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'archive_trial'))
from installed import bind
from release import check, read, sha


def extract(store, target):
    from proof_mirror import PARTS, local, raw
    import reader
    pins = json.loads(read(store/'pins.json', 16384))
    reader.validate(target, pins)
    check(target['height'] == 11, 'Incomplete trial')
    def load(key):
        check(reader.ref(key), 'Invalid reference')
        b = local(store,key)
        value = json.loads(b)
        check(raw(value) == b, 'Noncanonical object')
        return value
    key = target['root']
    rows = []
    for h in range(11,0,-1):
        entry = load(key)
        if h == 11:
            profile = entry['profile']
        reader.check_chunk(entry,h,profile)
        rows.append({k:load(entry[k]) for k in PARTS})
        key = entry['previous']
    return raw(dict(pins=pins, profile=load(profile), rows=rows[::-1], target=target))


def verify(data):
    import reader
    from proof_mirror import PARTS, raw, cid
    from qualification.distributed_peer import leader
    obj = json.loads(data)
    check(raw(obj)==data and set(obj)=={'pins','target','profile','rows'}, 'Proof format')
    pins, target, profile, rows = (obj[k] for k in ('pins','target','profile','rows'))
    reader.validate(target,pins)
    check(target['height']==len(rows)==11 and set(profile)=={'chain','pin','policy','genesis'} and
          profile['pin']==pins['pin'] and profile['chain']==pins['chain'], 'Wrong history')
    profile_id = cid(raw(profile))
    chain = reader.StandardNativeLedger(profile['genesis'], reader.c)
    check(reader.browser_access.test_network(chain) and chain.chain_id==pins['chain'], 'TEST only')
    reader.history.require_dual_family_witnesses(profile['policy'])
    initial = ['seat-'+x for x in 'abcd']
    final = initial[:3]+['seat-e']
    accounts = dict(alice=[100,0],bob=[100,0],sponsor=[9799,0],recipient=[1,0],fees=[0,0])
    guests = set()
    payers = []
    events = []
    prior = previous = None
    with closing(sqlite3.connect(':memory:')) as seen:
        seen.execute('CREATE TABLE seen(id TEXT PRIMARY KEY)')
        for h,row in enumerate(rows,1):
            check(set(row)==set(PARTS), 'Unexpected input')
            seal, cp, receipts = row['seals'], row['checkpoints'], row['receipts']
            roster = initial if h <= 10 else final
            check(sorted(chain.state['validators'])==roster and chain.quorum==3, 'Wrong pre-block roster')
            missing = 'seat-'+'dabcabcddda'[h-1]
            votes = [n for n in roster if n!=missing]
            block = seal['native_block']
            for group in (seal['prevotes']['signatures'],seal['precommits']['signatures'],block['certificate']):
                check(sorted(group)==votes, 'Wrong quorum')
            changed = int(5<=h<=8)
            check(seal['proposal']['round']==changed and len(seal['timeouts'])==changed and
                  seal['proposal']['validator']==leader(roster,changed,h), 'Wrong leader')
            if changed:
                check(sorted(msg['validator'] for msg in seal['timeouts'][0])==votes, 'Timeout votes')
            chain, prior, ids = reader.advance(chain,profile,pins,prior,seal,cp,receipts,seen)
            check(sorted(chain.state['validators'])==(initial if h<10 else final), 'Wrong post-block roster')
            tx, = block['body']['transactions']
            body = tx['body']
            terms = body['payload']
            if h==1:
                check(body['kind']=='advance_profile' and terms['stage']=='compute', 'Profile')
            elif h<=4:
                who = terms['account']
                check(body['kind']=='sponsor_account' and body['actor']=='sponsor' and
                      terms['amount']==100 and terms['fee']==14 and who not in accounts, 'Grant')
                accounts[who] = [100,0]
                guests.add(who)
                accounts['sponsor'][0] -= 114
                accounts['sponsor'][1] += 1
                accounts['fees'][0] += 14
            elif h==10:
                check(body['kind']=='replace_validator' and terms['incoming']=='seat-e' and
                      terms['outgoing']=='seat-d', 'Replacement')
            else:
                who = body['actor']
                check(body['kind']=='transfer' and terms==dict(to='bob',amount=h,fee=9) and
                      who in guests and body['nonce']==accounts[who][1], 'Payment')
                payers.append(who)
                accounts[who][0] -= h+9
                accounts[who][1] += 1
                accounts['bob'][0] += h
                accounts['fees'][0] += 9
            actual = {k:[v['balance'],v['nonce']] for k,v in chain.state['accounts'].items()}
            check(accounts==actual and sum(x[0] for x in actual.values())==10000, 'Economic mismatch')
            refs = {k:cid(raw(row[k])) for k in PARTS}
            if h==1:
                first = dict(schema='join-native-history-1',profile=profile_id,**{k:[refs[k]] for k in PARTS})
                check(cid(raw(first))==pins['cid'], 'Origin')
            previous = cid(raw(dict(schema='node-native-chunk-1',height=h,profile=profile_id,
                                    previous=previous,**refs)))
            events.append(dict(height=h, tx=ids[0], receipt=refs['receipts'], chunk=previous,
                         votes=votes, round=changed, proposer=seal['proposal']['validator'],
                         witnesses=len(cp['approvals']), kind=body['kind']))
        check(seen.execute('SELECT count(*) FROM seen').fetchone()==(11,), 'Duplicated settlement')
    check(previous==target['root'] and chain.tip==target['tip'] and
          set(payers[:3])==guests and payers[:3]==payers[3:], 'Tip or wallet mismatch')
    return dict(chain=pins['chain'], first=pins['cid'], events=events,
                historical_wallets=[accounts[k] for k in payers[:3]], recipient=accounts['bob'],
                fees=accounts['fees'][0], total=10000, current_balance=None, field_verified=False)


def mirror_inputs(data, folder):
    """Export only verified public objects, from one closed TEST history, to a new directory."""
    from proof_mirror import PARTS, cid, raw
    obj = json.loads(data)
    folder.mkdir(mode=0o700)
    def put(value):
        b = raw(value)
        key = cid(b)
        with (folder/key).open('xb') as stream:
            stream.write(b)
        return key
    profile = put(obj['profile'])
    previous = None
    for h,row in enumerate(obj['rows'],1):
        refs = {k:put(row[k]) for k in PARTS}
        if h==1:
            first = put(dict(schema='join-native-history-1',profile=profile,**{k:[refs[k]] for k in PARTS}))
            check(first==obj['pins']['cid'], 'First manifest changed')
        previous = put(dict(schema='node-native-chunk-1',profile=profile,previous=previous,height=h,**refs))
    check(previous==obj['target']['root'], 'Wrong export target')
    for name in ('pins','target'):
        with (folder/(name+'.json')).open('xb') as stream:
            stream.write(raw(obj[name]))


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('app',type=Path)
    p.add_argument('archive',type=Path)
    p.add_argument('--export',type=Path,help='New public proof directory for the offline mirror check')
    option=p.add_mutually_exclusive_group(required=True)
    option.add_argument('--from-run',type=Path)
    option.add_argument('--sha256')
    a=p.parse_args()
    bind(a.app.resolve())
    import reader
    reader.engine.keyless()
    if a.from_run:
        data=extract(a.from_run/'verified',json.loads(read(a.from_run/'target.json',16384)))
        summary=verify(data)
        packed=lzma.compress(data)
        with a.archive.open('xb') as f:
            f.write(packed)
    else:
        packed=read(a.archive, 8<<20)
        check(sha(packed)==a.sha256, 'Archive digest')
        decoder=lzma.LZMADecompressor(memlimit=64<<20)
        data=decoder.decompress(packed, max_length=16<<20)
        check(decoder.eof and not decoder.unused_data,'Bounded archive required')
        summary=verify(data)
    if a.export:
        mirror_inputs(data, a.export)
    print(json.dumps(dict(summary,sha256=sha(packed),bytes=len(packed)),indent=2))


if __name__=='__main__':
    main()
