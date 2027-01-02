"""Read-only actual keyless TEST replay of strategic v2; public aggregate excludes ledger data."""
from pathlib import Path
import argparse,hashlib,json,sys,subprocess
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--history-root',type=Path,required=True);a=p.parse_args()
src=a.source.resolve()
REV="5c0edbde6f0cecd8ee92a0dc1947d61b896349bb"
assert subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD']).decode().strip()==REV
assert subprocess.check_output(['git','-C',str(src),'status','--porcelain']).decode().strip()==''
sys.path.insert(0,str(src))
from cryptogenesis import strategic_allocation_research as S, potential_research as P, ledger as L, sdk
from qualification.native_history import NativeHistory
from qualification.unified_rules import StandardNativeLedger
assert hashlib.sha256(Path(S.__file__).read_bytes()).hexdigest()=="cd34c194571f69aabc06e05dbd70c0effe5506a7d963478f564830d2c5500a3f"
records=[]; controls=[]
for tag in ('expiry','flex'):
 d=a.history_root/('strategic-award-'+tag)
 def load(n):return json.loads((d/n).read_bytes())
 g=load('genesis.json');summary=load('summary.json');p0=summary['head']
 l0=StandardNativeLedger(g)
 assert g[S.FIELD]['instrument']['source_sha256']==S.pins()
 h=NativeHistory(g,p0['chain_id'],lambda n:load(f'seal-{n}.json'))
 l,_=h.advance(p0['height'],p0['block_id'],checkpoint=p0)
 assert l.height==p0['height'] and l.state_commitment()==p0['state_root']
 m=l.state[S.FIELD];personal=g[S.FIELD]['instrument']['personal']
 assert l0.state['accounts'][personal]['balance']==S.OPEN
 assert l.state['accounts'][personal]['balance']==S.OPEN
 assert int(sdk.native_supply(l)['total'])<=S.LIMIT
 assert int(sdk.native_supply(l)['total'])==S.OPEN+sum(m['issued'].values())
 assert bool(m['opening'])==(tag=='flex')
 if tag=='flex':assert m['retired_at'] is not None and len(m['appointed'])>=S.quorum(g[S.FIELD]['instrument']['candidates'])
 records.append(dict(mode='additional-opening' if tag=='flex' else 'no-additional-opening',height=l.height,
   certified_root_matches=True,exact_source_matches=True,personal_opening_and_holding_fixed=True,lifetime_cap_ok=True,retirement_recorded=m['retired_at'] is not None,
   direct_strategic_award_observed=bool(m['awards']),earned_claim_observed=bool(m['claims']),all_claims_paid=all(c['status']=='paid' for c in m['claims'].values()),producer_negative_controls=len(summary['refusals'])))
 # The actual strategic configure rejects incompatible profile fields prior to
 # evaluating a changed instrument's signatures. Exercise that specific gate.
 for field in ('potential_research','founder_authority','financial_authority','test_federation','omega_reserve','omega_treasury','monetary_constitution','governors','native_compute','valueless_profile_progression','continuity_test','opening_continuity'):
  changed=dict(g);changed[field]=P.policy() if field=='potential_research' else None
  try:S.configure(l0,changed,l0.state,int(sdk.native_supply(l0)['total']))
  except L.LedgerError as e:assert 'separate unadopted strategic origin only' in str(e);controls.append(dict(mode=tag,field=field,refused=True))
  else:raise AssertionError(field)
# Both actual modules exist in one source tree, but not a lawful composed genesis:
print(json.dumps(dict(source_revision=REV,source_module_sha256=hashlib.sha256(Path(S.__file__).read_bytes()).hexdigest(),
history_results=records,composition_controls=controls,operative_composed_profile=False,
scope="Exact synthetic signed native TEST replay. Separate keyless histories and actual configure gate, not external authority, public operation, real allocation or economic evidence. No balances, recipient identities, opening amounts, ledger origins or strategic plan disclosed."),indent=2,sort_keys=True))
