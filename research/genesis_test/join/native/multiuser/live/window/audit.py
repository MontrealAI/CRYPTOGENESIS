"""Check a pinned viewing or pilot history with native execution, never the feed alone."""
from pathlib import Path
import json
import sys
from importlib.metadata import version
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from exercise import PILOT, SHOW, cid, raw, sha
from port import replay


def require(test, message):
    if not test:
        raise ValueError(message)


def classify(body):
    kind, p = body['kind'], body['payload']
    if kind == 'advance_profile':
        return p['stage']
    if kind == 'replace_validator':
        require((p['outgoing'], p['incoming']) == ('seat-d', 'seat-e'), 'wrong turnover')
        return 'replace'
    if kind == 'admit_capability':
        return 'growth'
    if kind == 'sponsor_account':
        require(body['actor']=='sponsor' and p['amount']==100, 'grant')
        return 'grant'
    if kind == 'compute':
        require(p['input']['job']=='join-qualification', 'wrong Job')
        if p['action']=='job_commission':
            require(p['input']['amount']==40, 'wrong stake')
        return p['action']
    require(kind=='transfer', 'unexpected instruction')
    who = ['sponsor','alice','bob','recipient'].index(body['actor'])
    return f"{who} {p['to']} {p['amount']}"


def audit(folder, pilot):
    require(version('wasmtime')=='51.0.0', 'engine')
    load = lambda name: json.loads((folder/name).read_bytes())
    doc = load('trial.json')['history']
    entries = load('entries.json')
    retry = load('retry.json')
    url = urlsplit((folder/'link').read_text().strip())
    require(url.scheme=='https' and url.path=='/' and url.fragment.startswith('room/'), 'URL')
    room = url.fragment[5:]
    require(len(room)==64 and all(x in '0123456789abcdef' for x in room), 'anchor')
    chain, _, rows = replay(doc, False, recover=True)
    require(len(entries)==len(rows) and len(rows)<=40, 'length')
    manifest = dict(schema='join-native-history-1',
                    profile=cid(raw({k:doc[k] for k in ['chain','pin','genesis','policy']})),
                    seals=[], checkpoints=[], receipts=[])
    track = 'pilot' if pilot else 'show'
    script, events, amounts, fees = [], [], set(), set()
    seen_states = set()
    for i, (entry, row) in enumerate(zip(entries,rows,strict=True)):
        for k in ['seals','checkpoints','receipts']:
            manifest[k].append(cid(raw(doc[k][i])))
        root = cid(raw(manifest))
        require(entry['cid']==root and entry['height']==i+1 and entry['chain']==chain.chain_id, 'prefix')
        require(len(row['ids'])==1 and entry['ids']==row['ids'] and len(row['certificate'])>=3, 'certificate')
        tx = row['ids'][0]
        body = doc['seals'][i]['native_block']['body']['transactions'][0]['body']
        p = body['payload']
        require(sha(raw(body)) in entry['requests'], 'request')
        status = doc['checkpoints'][i]['statement']
        require(row['receipt']['state_root']==status['state_root'] and status['state_root'] not in seen_states,'effect')
        seen_states.add(status['state_root'])
        label = entry['track']
        if i == 0:
            require(label=='bootstrap' and classify(body)=='compute', 'bootstrap')
        elif label == track:
            script.append(classify(body))
            fees.add(row['fees'])
            if body['kind']=='transfer':
                amounts.add(p['amount'])
        else:
            require(label=='visitor' and (body['actor'].startswith('guest-') or body['kind']=='sponsor_account'), 'track')
        receipt = f'https://{url.netloc}/#receipt/{room}/{root}/{tx}'
        events.append(dict(height=i+1,track=label,block=status['block_id'],issued=status['issued_at'],
                           action=p.get('action',p.get('stage',body['kind'])),sender=body['actor'],
                           destination=p.get('to',p.get('account',p.get('input',{}).get('job'))),
                           amount=p.get('amount',p.get('input',{}).get('amount')),fee=row['fees'],
                           transaction=tx,settlement=row['settlements'][0],signers=row['certificate'],
                           root=root,receipt=receipt))
    require(script==(PILOT if pilot else SHOW) and len(fees)>=3 and len(amounts)>=2, 'sequence')
    matches = [e for e in events if e['transaction']==retry['id']]
    require(len(matches)==1 and matches[0]['track']==track and matches[0]['action']=='transfer'
            and matches[0]['block']==retry['sameTip'] and retry['queueDuplicates']==4
            and retry['refused']==['LedgerError','stale account nonce or policy version'], 'retry')
    jobs = chain.state['compute']['jobs']
    job = jobs['join-qualification']
    require(job['status']=='settled' and job['escrow']==0 and job['amount']==40, 'Job')
    escrow = sum(j['escrow'] for j in jobs.values())
    total = escrow + sum(b for b,nonce in rows[-1]['accounts'].values())
    require(total==10000 and sum(r['fees'] for r in rows)==rows[-1]['accounts']['fees'][0], 'conservation')
    return dict(scope=track,room=room,chain=chain.chain_id,height=len(events),scripted=len(script),
                watched=0 if pilot else len(script),escrow=escrow,total=total,fees=rows[-1]['accounts']['fees'][0],
                retry=retry['id'],events=events)


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--preflight',action='store_true')
    opts=parser.parse_args()
    print(json.dumps(audit(opts.folder,opts.preflight),indent=2))
