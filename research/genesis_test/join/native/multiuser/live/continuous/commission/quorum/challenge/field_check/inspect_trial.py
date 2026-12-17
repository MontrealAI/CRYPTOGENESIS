"""Offline TEST replay and consistency checks. No service, signer, network or field authority."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]/'archive_trial'))
from installed import bind
from release import check, read, sha


def distinct(items):
    result = dict(items)
    check(len(result) == len(items), 'Duplicate key')
    return result


def pinned(path, expected, limit=16384):
    data = read(path, limit)
    check(sha(data) == expected, 'External digest mismatch')
    return json.loads(data, object_pairs_hook=distinct)


def replay(store, pins, target):
    import reader
    from proof_mirror import PARTS, raw, cid, LIMIT

    def get(key, limit=LIMIT):
        check(reader.ref(key), 'CID format')
        data = read(store/key, limit)
        check(cid(data) == key, 'CID mismatch')
        value = json.loads(data)
        check(raw(value) == data, 'Noncanonical object')
        return value

    reader.engine.keyless()
    reader.validate(target, pins)
    check(target['height'] <= 10000, 'Trial index bound')
    index = []
    key = target['root']
    for height in range(target['height'], 0, -1):
        row = get(key, 4096)
        if not index:
            profile = row['profile']
        reader.check_chunk(row, height, profile)
        index.append(key)
        key = row['previous']
    first = dict(schema='join-native-history-1', profile=profile, **{k:[row[k]] for k in PARTS})
    check(get(pins['cid']) == first, 'First manifest')
    doc = get(profile)
    check(set(doc) == {'genesis','chain','policy','pin'} and doc['chain'] == pins['chain']
          and doc['pin'] == pins['pin'], 'Profile mismatch')
    policy = doc['policy']
    reader.history.require_dual_family_witnesses(policy)
    chain = reader.StandardNativeLedger(doc['genesis'], reader.c)
    check(reader.browser_access.test_network(chain) and chain.chain_id == pins['chain'], 'TEST only')
    previous = None
    blocks = {}
    with closing(sqlite3.connect(':memory:')) as seen:
        seen.execute('CREATE TABLE seen(id TEXT PRIMARY KEY)')
        for h, key in enumerate(reversed(index), 1):
            row = get(key, 4096)
            seal, cp = get(row['seals']), get(row['checkpoints'])
            before, quorum = set(chain.state['validators']), chain.quorum
            chain, previous, ids = reader.advance(chain, doc, pins, previous, seal, cp,
                                                  get(row['receipts']), seen)
            native = seal['native_block']
            signed = set(native['certificate']) | {seal['proposal']['validator']}
            for phase in ('prevotes', 'precommits', 'prior_prevotes'):
                if seal[phase]:
                    signed.update(seal[phase]['signatures'])
            signed.update(msg['validator'] for group in seal['timeouts'] for msg in group)
            body = [tx['body'] for tx in native['body']['transactions']]
            txs = {tx:(v['kind'], v['payload']['account'] if v['kind']=='sponsor_account'
                       else v.get('actor')) for tx,v in zip(ids, body, strict=True)}
            stmt = cp['statement']
            blocks[h] = dict(chunk=key, receipt=row['receipts'], txs=txs, signed=signed,
                             roster=before, quorum=quorum, after=set(chain.state['validators']),
                             approvals=set(cp['approvals']), issued=stmt['issued_at']*1000,
                             expires=stmt['valid_until']*1000)
    check(chain.tip == target['tip'] and chain.height == target['height'], 'Tip mismatch')
    return blocks, set(policy['witnesses']), policy['witness_threshold']


def exact(obj, names):
    check(type(obj) is dict and set(obj) == set(names.split()), 'Unexpected record shape')


def number(n):
    check(type(n) is int and 0 < n < 2**63, 'Expected positive integer')
    return n


def sequence(record, names, last):
    for name in names.split():
        now = number(record[name])
        check(now > last, 'Overlapping or misordered timestamps')
        last = now
    return last


def assess(notes, target, blocks, witnesses, threshold):
    """Cross-check redacted observer statements against already replayed blocks."""
    exact(notes, 'schema target hosts original outages below_quorum')
    check(notes['schema']=='host-loss-1' and notes['target']==target, 'Different history')
    number(notes['target']['height'])
    hosts = notes['hosts']
    check(type(hosts) is dict and 2 <= len(hosts) <= 256, 'Host inventory')
    for name, specs in hosts.items():
        exact(specs, 'operator network power seats witnesses')
        for label in (name, specs['operator'], specs['network'], specs['power']):
            check(re.fullmatch('[A-Za-z0-9_-]{1,48}', label), 'Expected opaque alias')
        for role in ('seats', 'witnesses'):
            check(type(specs[role]) is list, 'Expected role list')
    for field in ('operator','network','power'):
        check(len({s[field] for s in hosts.values()}) == len(hosts), 'Shared failure domain')

    original = notes['original']
    exact(original, 'height tx receipt verified_ms')
    start = number(original['height'])
    base = blocks[start]
    kind, actor = base['txs'][original['tx']]
    check(kind == 'transfer' and base['receipt']==original['receipt'] and
          any(('sponsor_account',actor) in blocks[h]['txs'].values() for h in range(1,start)),
          'First payment or grant missing')
    roster, quorum = base['roster'], base['quorum']
    for role, expected, minimum in [('seats',roster,quorum), ('witnesses',witnesses,threshold)]:
        assigned = [seat for host in hosts.values() for seat in host[role]]
        check(len(assigned)==len(set(assigned)) and set(assigned)==expected, 'Unassigned or duplicate role')
        check(all(len(expected)-len(host[role]) >= minimum for host in hosts.values()),
              'Single loss removes quorum')
    last = number(original['verified_ms'])
    check(base['issued'] <= last < base['expires'], 'Stale original')
    check(type(notes['outages']) is list and len(notes['outages'])==len(hosts), 'Incomplete rotation')
    done, devices, sessions, timings = set(), set(), set(), []
    previous = start
    for x in notes['outages']:
        exact(x, 'host off_ms joined_ms read_ms sent_ms final_ms on_ms caught_ms resumed_ms '
                 'gateway discovery admission mirror device session original_tx original_receipt '
                 'before height tx chunk caught_chunk resumed_height')
        host = x['host']
        check(host in hosts and host not in done, 'Missing or repeated host')
        done.add(host)
        check(all(x[k] in hosts and x[k]!=host for k in ('gateway','discovery','admission','mirror')),
              'Lost route used')
        check(x['device'] in ('cellular-iphone-safari','external-desktop') and
              re.fullmatch('[a-f0-9]{64}', x['session']) and x['session'] not in sessions, 'Fresh participant')
        devices.add(x['device'])
        sessions.add(x['session'])
        last = sequence(x, 'off_ms joined_ms read_ms sent_ms final_ms on_ms caught_ms resumed_ms', last)
        check(x['original_tx']==original['tx'] and x['original_receipt']==base['receipt'],
              'Wrong historical receipt')
        before, height, resumed = map(number, (x['before'], x['height'], x['resumed_height']))
        check(previous <= before < height < resumed <= len(blocks), 'Stale or overlapping interval')
        check(blocks[before]['issued'] <= x['off_ms'] < blocks[before+1]['issued']
              and x['off_ms'] < blocks[before]['expires'], 'Off boundary')
        check(blocks[height]['issued'] <= x['final_ms'] < blocks[height]['expires'] and
              x['sent_ms'] < blocks[height]['issued'] and x['on_ms'] < blocks[height+1]['issued'],
              'Payment outside outage or expired')
        missing, absent = set(hosts[host]['seats']), set(hosts[host]['witnesses'])
        for h in range(before+1, height+1):
            b = blocks[h]
            check(b['signed'].isdisjoint(missing) and b['approvals'].isdisjoint(absent),
                  'Offline role participated')
        block, back = blocks[height], blocks[resumed]
        check(block['txs'][x['tx']][0]=='transfer' and x['chunk']==x['caught_chunk']==block['chunk'],
              'Missing payment or catch-up')
        check(x['caught_ms'] < back['issued'] <= x['resumed_ms'] < back['expires']
              and missing <= back['signed'] and absent <= back['approvals'],
              'No evidence of return')
        previous = resumed
        timings.append(dict(discovery=x['joined_ms']-x['off_ms'], receipt=x['read_ms']-x['joined_ms'],
                            finality=x['final_ms']-x['sent_ms'], catchup=x['caught_ms']-x['on_ms']))
    check(len(devices)==2, 'Missing device class')

    q = notes['below_quorum']
    exact(q, 'height unavailable pending_ms read_ms restored_ms final_ms retry_ms tx retry_tx '
             'original_receipt writes current_balance paused_chunk historical_chunk')
    sequence(q, 'pending_ms read_ms restored_ms final_ms retry_ms', last)
    unavailable = q['unavailable']
    check(type(unavailable) is list and len(set(unavailable))==len(unavailable)
          and set(unavailable) < set(hosts), 'Invalid quorum outage')
    remaining = roster.difference(*(hosts[k]['seats'] for k in unavailable))
    check(len(remaining) < quorum and q['writes'] is False and q['current_balance'] is None,
          'No safe suspension')
    height = number(q['height'])
    check(previous <= height < len(blocks), 'Invalid pause height')
    for h in range(start, height+2):
        b = blocks[h]
        check(b['roster']==b['after']==roster and b['quorum']==quorum, 'Roster changed during trial')
    paused, recovered = blocks[height], blocks[height+1]
    check(q['original_receipt']==base['receipt'] and
          q['paused_chunk']==q['historical_chunk']==paused['chunk'], 'History changed while paused')
    check(paused['issued'] <= q['pending_ms'] < paused['expires'] and
          q['restored_ms'] < recovered['issued'] <= q['final_ms'] < recovered['expires']
          and q['tx']==q['retry_tx'] and recovered['txs'][q['tx']][0]=='transfer' and
          sum(q['tx'] in b['txs'] for b in blocks.values())==1, 'Pending transaction mismatch')
    return dict(observations='consistent_only', host_count=len(done), observed_ms=timings,
                recovery_ms=q['final_ms']-q['restored_ms'])


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path)
    parser.add_argument('store', type=Path)
    parser.add_argument('pins_sha256')
    parser.add_argument('target_sha256')
    parser.add_argument('--trial', nargs=2, metavar=('NOTES','SHA256'))
    args = parser.parse_args()
    pins = pinned(args.store/'pins.json', args.pins_sha256)
    target = pinned(args.store/'target.json', args.target_sha256)
    bind(args.app.resolve())
    blocks, witnesses, threshold = replay(args.store, pins, target)
    observed = set().union(*(b['approvals'] for b in blocks.values()))
    result = dict(state='verified_history', height=len(blocks), field_verified=False, writes=False,
                  current_balance=None, observations='absent', witnesses=len(witnesses),
                  witness_threshold=threshold, observed_witnesses=len(observed),
                  observed_witness_margin=len(observed)-threshold)
    if args.trial:
        notes = pinned(Path(args.trial[0]), args.trial[1], 1<<20)
        result.update(assess(notes, target, blocks, witnesses, threshold))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (KeyError, TypeError, IndexError, OSError, sqlite3.Error, RecursionError):
        sys.exit('Incomplete or invalid TEST input')
    except ValueError as exc:
        sys.exit('Trial refused: '+str(exc)[:100])
