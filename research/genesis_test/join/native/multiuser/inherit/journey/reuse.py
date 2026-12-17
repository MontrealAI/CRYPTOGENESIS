"""Compare the exact worker report with ordinary one-pass analysis on a verified chain.

Counterbalanced. No reward or cost-saving claim without full effort data.
"""
import json,time,statistics,sys
from pathlib import Path
from reconcile import reconstruct
from port import replay,digest
from cryptogenesis.codec import digest as dual
source=(Path(__file__).resolve().parents[2]/'candidate/extension.py').read_text()
exec(source[source.index('def ensure('):source.index('class Party:')])


def ordinary(assignment):
    history=assignment['history']
    anchor=assignment['anchor']
    assert anchor['pin']==history['pin'] and anchor['chain']==history['chain']
    assert digest(history['checkpoints'][0])==anchor['head']
    report=replay(history,False)
    assert report['tip']==assignment['tip'] and report['rows'][0]['receipt']['block_hash']==anchor['tip']
    unique=set()
    sent=0
    for block in history['seals']:
        for envelope in block['native_block']['body']['transactions']:
            tx=envelope['body']
            if tx['kind']=='sponsor_account':
                account=tx['payload']['account']
                if account in unique:
                    raise ValueError('repeated grant')
                unique.add(account)
            elif tx['kind']=='transfer' and tx['actor'].startswith('guest-'):
                sent+=tx['payload']['amount']
    spec=dual('join-check-spec-1',dict(chain=history['chain'],root=assignment['root'],tip=report['tip'],
        task='reconcile visitor grants, transfers and all ledger fees through the pinned tip'))
    result=dict(grants=len(unique),sent=sent,blocks=len(history['seals']),fees=sum(r['fees'] for r in report['rows']))
    evidence=dual('join-check-result-1',[spec,result])
    return dict(report=result,spec=spec,evidence=evidence,verdict=dual('join-review-1',[spec,evidence,True]))


def run(folder):
    measurements=[]
    for n in (6,16):
        row=json.loads((folder/'run.json').read_text())['blocks'][n-1]
        for i in range(4):
            methods=[assess,ordinary]
            if i%2:
                methods.reverse()
            for method in methods:
                start=time.perf_counter_ns()
                cpu=time.process_time_ns()
                def read(cid):
                    from reconcile import cid as encode
                    raw=(folder/'blocks'/cid).read_bytes()
                    assert encode(raw)==cid
                    return json.loads(raw)
                index=read(row['cid'])
                assert index['schema']=='join-native-history-1'
                history=read(index['profile'])
                for k in ['seals','checkpoints','receipts']:
                    history[k]=list(map(read,index[k]))
                    assert len(history[k])==n
                observed=method(dict(history=history,anchor=json.loads((folder/'anchor.json').read_text()),
                            root=row['cid'],tip=history['checkpoints'][-1]['statement']['block_id']))
                encoded=json.dumps(observed,sort_keys=True)
                elapsed=(time.perf_counter_ns()-start)/1e6
                cpu=(time.process_time_ns()-cpu)/1e6
                assert observed==json.loads((folder/('first.json' if n==6 else 'second.json')).read_text())
                measurements.append(dict(method=method.__name__,blocks=n,round=i,elapsed_ms=elapsed,cpu_ms=cpu,
                            digest=digest(observed),bytes=len(encoded)))
    medians={method:statistics.median([r['elapsed_ms'] for r in measurements
            if r['blocks']==16 and r['method']==method]) for method in ['assess','ordinary']}
    return dict(repetitions=4,scope='local raw reads, verification, analysis and serialization',
                measurements=measurements,secondMedianMs=medians,
                comparison='faster' if medians['assess']<medians['ordinary'] else 'tie or slower',
                fullCost='unknown: implementation, review, commissioning, operating effort, rights, independent labor',
                verifiedBenefit=False)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    evidence=run(folder)
    (folder/'comparison.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(evidence['secondMedianMs'])
