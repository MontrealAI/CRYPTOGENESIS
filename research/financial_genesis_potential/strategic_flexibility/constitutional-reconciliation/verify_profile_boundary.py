"""Read-only installed native TEST replay and frozen-vs-necessity compatibility checks."""
import sys,json,hashlib,argparse
from pathlib import Path
from copy import deepcopy
from cryptogenesis import potential_research as P,ledger as L,sdk
from qualification.native_history import NativeHistory
from qualification.unified_rules import StandardNativeLedger
ap=argparse.ArgumentParser()
ap.add_argument('--manifest',required=True,type=Path)
ap.add_argument('--histories-root',required=True,type=Path)
args=ap.parse_args();root=args.histories_root
manifest=json.loads(args.manifest.read_bytes())
assert manifest['source']=='61f5555982ca5a80fe82355aba8fd3e69d2cb8d6'
for n,h in P.candidate_hashes().items():assert manifest['package_files'][n]==h
histories=[]
for tag in ('early','standdown','fallback','stale'):
 d=root/('consolidated-decay-'+tag)
 def load(name):return json.loads((d/name).read_bytes())
 g=load('genesis.json'); p=load('summary.json')['head']
 assert g[P.FIELD]==P.policy()
 l0=StandardNativeLedger(g)
 assert P.expected_supply(l0.state)==52_200_000*10**9
 assert len([x for x in l0.state['accounts'].values() if x['balance']>0])==1
 h=NativeHistory(g,p['chain_id'],lambda n:load(f'seal-{n}.json'))
 l,_=h.advance(p['height'],p['block_id'],checkpoint=p)
 assert l.state_commitment()==p['state_root'] and l.height==p['height']
 m=l.state[P.FIELD];iss=sum(m['issued'].values());res=sum(m['reserved'].values())
 assert l.state['accounts']['Owner']['balance']==P.OPEN
 assert P.OPEN+iss+res<=10**18 and iss>0
 assert int(sdk.native_supply(l)['total'])==P.OPEN+iss
 histories.append(dict(mode=tag,origin=p['chain_id'],height=l.height,root=p['state_root'],issued_after_open=iss,reserved=res,founder_atoms=P.OPEN,monetary=sdk.native_supply(l),frozen_opening='INCOMPATIBLE: one opening account, 52.2M TEST rather than five accounts / 1B',frozen_conservation='INCOMPATIBLE: certified creation after opening rather than zero',profile_hashes=P.candidate_hashes()))
 assert l0.state[P.FIELD]['claims']=={}
controls=[]
for field in ('financial_authority','test_federation','omega_reserve','omega_treasury','monetary_constitution','founder_authority','contribution_pool','valueless_profile_progression'):
 wrong=dict(g);wrong[field]=None
 # This deliberately calls the actual configure gate with already valid fixture state.
 # It is not a claim that malformed envelopes reached an entire genesis parser.
 try:P.configure(wrong,l0.state,P.OPEN)
 except L.LedgerError as e:assert 'incompatible monetary authority' in str(e);controls.append(dict(field=field,reason=str(e)))
 else:raise AssertionError(field)
wrong=dict(g);wrong.pop('governors')
try:P.configure(wrong,l0.state,P.OPEN)
except L.LedgerError as e:assert 'sustained valueless native rounds' in str(e);controls.append(dict(field='no-governors',reason=str(e)))
else:raise AssertionError('zero-G admitted')
print(json.dumps(dict(installed_source=manifest['source'],installed_wheel_sha256=manifest['wheel_sha256'],histories=histories,configure_refusals=controls,fixture_height_limit=P.B_END,scope='keyless detached replays; separate native TEST profiles; no authority/adoption, no physical operators, no AWS mutation'),indent=2,sort_keys=True))
