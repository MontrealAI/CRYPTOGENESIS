"""Authenticate the two exact research inputs. No network. No historical writes."""
import argparse, hashlib, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = {
 "439": ["773610fd190765da81d03cad25b6ef96e398db68","research/r318_mixed_lab",
  "COMMITTEE-OPTIMIZATION.md committee_optimizer.py COMMITTEE-OPTIMIZATION-SUMMARY.json "
  "GROUP-COUNTED-COMMITTEE.md FAULT-DOMAIN-COMMITTEE.md "
  "COMMITTEE-FORTYNINE-CHANNELS-REJOIN.md COMMITTEE-FORTYNINE-CHANNELS-REJOIN-RESULT.json "
  "COMMITTEE-LIVE-FOUR-OUTCOME.md COMMITTEE-LIVE-SHARED-OUTCOME.md "
  "COMMITTEE-LIVE-SHARED-OUTCOME-SUMMARY.json COMMITTEE-LIVE-SHARED-OUTCOME-DETACHED.json "
  "COMMITTEE-LIVE-SHARED-OUTCOME-ADVERSE-DETACHED.json"],
 "449": ["ad3d11c4138182a0e8a56f9d31ce876d1a53f449","research/tokenogenesis_omega",
  "SHA256SUMS design.md register.csv selection.py selection.json selection.md batch.py "
  "batch.json batch.md joint.json joint.md verification.json"]}

def investigate(d439, d449):
    folders = {"439": d439, "449": d449}
    lock={}
    for key, (sha, folder, names) in PIN.items():
        files={}
        lock[key]={"commit":sha, "directory":folder, "sha256":files}
        for name in names.split():
            data=(folders[key]/name).read_bytes()
            files[name]=hashlib.sha256(data).hexdigest()
    def read439(name): return json.loads((d439/('COMMITTEE-'+name+'.json')).read_bytes())
    def read449(name): return json.loads((d449/(name+'.json')).read_bytes())
    src=lock['439']['sha256']
    opt=read439('OPTIMIZATION-SUMMARY')
    assert opt['source_sha256']==src['committee_optimizer.py']
    assert opt['native_constraints']==[13,128,2097152]
    h=read439('FORTYNINE-CHANNELS-REJOIN-RESULT')
    assert h['source_counts']=={'local-quorum':33,'peer-sync':16}
    assert h['duplicate_original_intent_refused'] and h['independently_verified_exact_native_block']==49
    summaries=[read439('LIVE-SHARED-OUTCOME-'+key) for key in ('ADVERSE-DETACHED','DETACHED','SUMMARY')]
    v2, v3, controller=summaries
    for name, digest in src.items():
        if name.startswith('COMMITTEE-LIVE-SHARED-OUTCOME-'):
            assert digest in (d439/'COMMITTEE-LIVE-SHARED-OUTCOME.md').read_text()
    assert v2['origin'] != v3['origin'] == controller['origin'] != h['origin']
    assert all(z['supply_atoms']==10**18 for z in [h, v2, v3, controller])
    assert v3['tip']==controller['tip'] and len(controller['final_statuses'])==4
    assert all(st['tip']==v3['tip'] for st in controller['final_statuses'])
    assert len({st['state_root'] for st in controller['final_statuses']})==1
    assert v3['openssl_original_pass']==v3['openssl_one_bit_refused']==86
    assert v3['altered_seals_refused']==12
    metrics=[m for v in controller['transport'].values() for m in v['completed'].values()]
    summary={k:sum(m[k] for m in metrics) for k in
             ['requests','response_body_bytes','interrupted','same_snapshot_recoveries','shared_hits','interned']}
    assert list(summary.values())==[1739,4855371,4,2,159,167]
    published=(d449/'SHA256SUMS').read_text().splitlines()
    for name,digest in lock['449']['sha256'].items():
        if name!='SHA256SUMS': assert f'{digest}  {name}' in published
    v=read449('verification')
    for k,total in v['totals'].items():
        assert sum(row[k] for row in v['cohorts'].values())==total
    j=read449('joint')
    assert len(j)==len({(r['R'],r['H'],r['mode'],r['rule']) for r in j})==72
    chosen=[r for r in j if r['R']==144 and r['mode']=='self' and r['H']==0]
    assert len(chosen)==2
    for row in chosen:
        assert row['orders']==v['totals']['fixed_filled' if row['rule']=='fixed' else 'best_filled']
        assert row['fee_only_paths']==2 and row['receipts']==row['orders']*60
    return dict(inputs=lock, scope="Source-bound summary checks. Prior signed histories not re-executed by lineage.py.",
         v3_transport=summary, local49=h['source_counts'], prior_batch=read449('batch')['tests'],
         prior_funding=chosen, chosen_selection=[r for r in read449('selection')['choices'] if r['offline_pct']==10])

if __name__=='__main__':
    if not __debug__: raise RuntimeError('assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mixed_lab',type=Path)
    parser.add_argument('tokenogenesis',type=Path)
    parser.add_argument('--replays',type=Path,help='Folder with clean batch.json and selection.json replays')
    args=parser.parse_args()
    observed=investigate(args.mixed_lab,args.tokenogenesis)
    if args.replays:
        for name in ('batch.json','selection.json'):
            assert (args.replays/name).read_bytes()==(args.tokenogenesis/name).read_bytes()
    assert observed==json.loads((HERE/'sources.json').read_bytes())
    print("PASS", sum(len(row['sha256']) for row in observed['inputs'].values()), "source digests",
          "including two byte-identical replays" if args.replays else "without replays")
