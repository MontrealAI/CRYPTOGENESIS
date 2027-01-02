"""Rebuild public-safe frozen R3.18 case/source/evidence crosswalk, never promote HOLD."""
import argparse,csv,io,hashlib,json,collections,zipfile
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
def load_csv(z,n):return list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'))))
def unique(rows,key):
 d={r[key]:r for r in rows};assert len(d)==len(rows);return d
def write(p,rows):
 with p.open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main(args):
 review=Path(args.review);prior=Path(args.prior);initial=Path(args.initial);alt=Path(args.alternate)
 assert sha(review.read_bytes())=='45ea0d04b54b3d5b508b0ac07260f0b73d0cc93fd9afdf2530a89aad5738810d'
 assert sha(prior.read_bytes())=='7d2488b283bbb9ad91500e04cb7a2e26f4383e0b25b9a84340d560b96e1ffb1b'
 assert sha(alt.read_bytes())=='d14aac0d63b1e433f9ec092c896ceff8cc8c532ef7ede26dac8b35bb29b004e9'
 out=Path(args.out);out.mkdir(exist_ok=True,parents=True)
 historical=unique(list(csv.DictReader(Path(args.historical).open(encoding='utf-8'))),'case_id')
 changes=json.loads(alt.read_bytes())
 changed_clauses={r['section'] for r in changes if r['doc']==1 and '.' in r['section']}
 changed_schedules={r['section'] for r in changes if r['doc']==3 and r['section'].startswith('A') and r['section'][1:].isdigit()}
 direct_ids={r['section'] for r in changes if r['doc']==4 and ('/' in r['section'] or r['section'].startswith('R'))}
 assert direct_ids=={'Q10/01','Q10/02','R312-01','R312-03','R312-07','R316-01'}
 # Leads are explicitly candidate targets, not implementation claims.
 leads={
  'A':'docs/constitution/r3.18/manifest.json; research/genesis_test/constitutional_testnet/constitution_register.py (legacy R3.3.3 only); cryptogenesis/assurance_requalification.py',
  'B':'cryptogenesis/ledger.py; cryptogenesis/archive.py; cryptogenesis/sdk.py; qualification/native_history.py; tests/test_sov_constitution.py',
  'C':'cryptogenesis/node.py; cryptogenesis/custody.py; qualification/live_admission.py; qualification/checkpoint_sync.py; qualification/unified_rules.py',
  'D':'cryptogenesis/wallet_enrollment.py; cryptogenesis/enrollment_gateway.py; cryptogenesis/browser_access.py; research/launch_acceptance/browser_open_test/AGGREGATE-RESULT.json',
  'E':'cryptogenesis/potential_research.py; cryptogenesis/necessity_decay_policy.py; cryptogenesis/reserve_mandates.py; sovereign_compute/native_jobs.py; cryptogenesis/ledger.py',
  'F':'cryptogenesis/founder_authority.py; cryptogenesis/founder_continuity.py; cryptogenesis/atomic_continuity.py; cryptogenesis/chartered_test.py; tests/test_chartered_panels.py; tests/test_opening_continuity.py',
  'G':'research/capacity_omega/CAPACITY-CONSENSUS-STATE-REGISTER.csv; qualification/stellar_state_wave_source.py; research/financial_genesis_potential/exponential_necessity/schedule-results.json'
 }
 # This is a scoped mapping of existing signed/local observations, not all cases.
 capacity_ids={'R34-01':'H25 separate metered EVM/resource profile, no hostile open-ordering acceptance',
 'R34-03':'H25 separate Prague EVM profile, 2,210,600 gas operation and metering; no all external contracts',
 'R35-05':'H25 retained policy replay, storage growth and above-2M EVM actual resource accounting; no unbounded storage or physical control',
 'R35-06':'H25 separate finite admission, exhaustion and resource renewals; no field pricing/traffic coverage',
 'R35-07':'H25 bounded measured resource policy renewals; no constitutional activation',
 'R314-07':'H25 capacity-policy renewals under isolated profile; no adopted constitutional machinery replacement'}
 browser_ids={'Q10/17':'EN browser H15 prior 43df exact source, Chromium synthetic user; current final revision requalification separate',
 'Q10/18':'FR browser H15 prior 43df exact source, Chromium synthetic user; current final revision requalification separate',
 'Q10/19':'H15 prior 43df browser fresh wallet context/relay recovery; physical device/user not observed',
 'Q10/20':'H15 prior 43df one payment post, interrupted response, competing tabs; no actual public user',
 'Q10/21':'H15 prior 43df certified native payment, 31+9; no open public field',
 'Q10/22':'H15 prior 43df independent browser recipient verification without private keys; local trust root',
 'Q10/24':'H15 prior 43df fresh context recovery; no actual next day or live public participation',
 'R312-11':'H15 prior 43df human-facing bilingual simulated wallet and independent reader; not complete parity on one latest origin'}
 monetary_ids={
 'Q10/01':'Necessity v2 native alternative opening only 52.2M TEST; differs from frozen five opening allocations',
 'Q10/02':'Necessity v2 creates 10,004,000 or 10,007,000 atoms after Genesis; lifetime cap preserved but explicitly not frozen no-issuance case',
 'Q10/03':'Native v2 refuses altered profile, source, cap, non-TEST; not exact R3.18 authority',
 'Q10/08':'Four native v2 detached history replays, 12+9+13+12 heights, separate TEST origins',
 'Q10/20':'Four native v2 exact original receipts, duplicate settlement refusal; separate wallet user evidence',
 'Q10/21':'Native v2 exact SEC4000 AB10M and applicable ECO3000 atoms settled, distinct valueless origins',
 'Q10/22':'Native v2 separate reader and wallet balance proofs, common-admin; not actual public independent device',
 'Q10/23':'Native v2 separate TEST-only enrollment rejects non-TEST profile; does not authorize broader deployment',
 'R32-09':'Closed quote and synthetic escrow funding, optional stand-down and preserved claims; real demand/security runway unresolved',
 'R33-02':'Native v2 funded exact finite offers, signed scope, H13 cut-off; not general concurrent standing mandates',
 'R34-06':'Native v2 same scoped fresh approval and source-bound reservation with finite escrow; not standing general mandate',
 'R36-02':'Native v2 comparisons include no-issuance options; no actual external revenue or indispensable service',
 'R36-03':'Native v2 exact scope and funding controls, synthetic fixture; not real complete costs or loss',
 'R311-04':'Native v2 actual fixed computational delivery/acceptance/settlement across four TEST origins; external economics synthetic',
 'R311-06':'Native v2 preservation of claims and cap reconciliation, no actual sovereign economic solvency',
 'R312-03':'Necessity v2 incompatible with five allocations/reserve-enrolled B; explicit composition blocker',
 'R312-07':'Necessity v2 cannot enroll five allocation custody or Founder authority; old five-allocation preservation remains separate',
 'R313-07':'Native v2 preserves earned prior ECO and refuses stale marker; not full contested independent remedy',
 'R314-02':'Native v2 complete closed order, no general recurring grant or standing approval',
 'R314-03':'Native v2 once-only reserved/effect cap checks, exact receipts; limited closed book',
 'R314-04':'Native v2 stale optional reapproval refuses; not general mandate cancellation or external conflicts',
 'R314-05':'Native v2 H13 closed scope; stale-earned origin retains claim but no successor payment route, incomplete',
 'R315-01':'Native v2 one scope and exact optional reapproval/debit, not recurring grant equivalence',
 'R315-02':'Native v2 one-off fixed settlement; exact 40+4/60+5 scoped R315 older evidence separate',
 'R316-01':'Native v2 alternate opening only 52.2M, zero institutional stock, 1B lifetime cap; not frozen full opening'}
 mapping_tests={
 'Q10/04':'test_opening_continuity', 'Q10/07':'test_chartered_hearings', 'Q10/03':'test_opening_continuity',
 'R3.1/F03':'test_opening_continuity','R32-05':'test_chartered_panels','R32-09':'test_genesis_funding_coverage',
 'R33-07':'test_chartered_coverage','R34-07':'test_chartered_hearings','R34-10':'test_opening_continuity',
 'R34-11':'test_chartered_coverage','R37-05':'test_opening_continuity','R37-06':'test_chartered_coverage',
 'R312-06':'test_opening_continuity','R312-08':'test_chartered_hearings','R312-10':'test_chartered_coverage',
 'R313-02':'test_opening_continuity','R313-03':'test_opening_continuity','R313-05':'test_chartered_panels',
 'R313-07':'test_chartered_hearings','R313-10':'test_chartered_hearings','R313-11':'test_opening_continuity',
 'R314-04':'test_chartered_hearings','R315-03':'test_chartered_panels','R316-02':'test_chartered_hearings',
 'R317-01':'test_chartered_panels'}
 with zipfile.ZipFile(review) as rz,zipfile.ZipFile(prior) as pz,zipfile.ZipFile(initial) as iz:
  assert rz.testzip() is None
  frozen_names=['source/R3.18-unified-acceptance-register.csv','source/R3.18-case-index.csv','source/R3.18-consolidated-clause-register.csv','source/R3.18-clause-case-links.csv','source/R3.18-schedule-case-links.csv','operations/R3.18-case-routes.csv']
  for n in frozen_names:assert rz.read(n)==pz.read(n),n
  exact=unique(load_csv(rz,frozen_names[0]),'case_id')
  index=unique(load_csv(rz,frozen_names[1]),'case_id')
  clauses=unique(load_csv(rz,frozen_names[2]),'clause')
  clinks=load_csv(rz,frozen_names[3]);slinks=load_csv(rz,frozen_names[4])
  routes=unique(load_csv(rz,frozen_names[5]),'case_id')
  prior_cases=unique(load_csv(pz,'register/Cases.csv'),'case_id')
  schedules=unique(load_csv(rz,'operations/R3.18-assurance-schedules.csv'),'schedule')
  r0=unique(load_csv(iz,'coverage-routing.csv'),'case_id')
  assert len(exact)==163==len(index)==len(routes)==len(prior_cases)==len(r0)
  assert set(exact)==set(index)==set(routes)==set(prior_cases)==set(r0)==set(historical)
  assert len(clauses)==210 and len(schedules)==34 and len(clinks)==2994 and len(slinks)==464
  commitments=json.loads(rz.read('source/R3.18-source-commitments.json'))
  for n,h in commitments['exact_source_sha256'].items():assert sha(rz.read('source/'+n))==h
  assert collections.Counter(r['technical_status'] for r in prior_cases.values())=={'PASS':12,'HOLD':151}
  pnames=set(pz.namelist())
  cl_by=collections.defaultdict(list);sl_by=collections.defaultdict(list)
  for r in clinks:cl_by[r['case_id']].append(r['clause'])
  for r in slinks:sl_by[r['case_id']].append(r['schedule'])
  rows=[]
  for k,r in exact.items():
   h=prior_cases[k];old=r0[k];cl=sorted(set(cl_by[k]));sl=sorted(set(sl_by[k]))
   assert r['disposition']==h['full_disposition']==old['operational_status']=='HOLD'
   assert r['minimum_demonstration']==h['minimum_demonstration']
   assert all(p in pnames or any(n.startswith(p.rstrip('/')+'/') for n in pnames) for p in h['evidence_paths'].split(';') if p)
   assert historical[k]['prior_scoped_technical']==h['technical_status'] and historical[k]['full_operational_disposition']=='HOLD'
   touched_cl=sorted(set(cl)&changed_clauses);touched_sl=sorted(set(sl)&changed_schedules)
   classification=('frozen-case wording differs in alternate' if k in direct_ids else 'linked changed provision; independent semantic reassessment required' if touched_cl or touched_sl else 'no direct change link; still independently qualify')
   notes=[]
   for label,d in [('native-necessity',monetary_ids),('capacity',capacity_ids),('browser',browser_ids)]:
    if k in d:notes.append(label+': '+d[k])
   rows.append(dict(case_id=k,schedule=r['schedule'],subject=r['subject'],references=r['references'],frozen_minimum=r['minimum_demonstration'],
     frozen_row_sha256=sha(json.dumps(r,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()),
     clause_ids=';'.join(cl),schedule_ids=';'.join(sl),prior_technical=h['technical_status'],prior_limit=h['scope_or_gap'],
     prior_recorded_evidence_keys=h['evidence_keys'],private_prior_evidence_path_commitment=sha(h['evidence_paths'].encode()),
     accountable_capacity=h['accountable'],historical_H16_observation=old['incremental_H16_observation'],historical_H23_observation=historical[k]['current_H23_observation'],historical_frozen_route=routes[k]['plan'],
     changed_clause_links=';'.join(touched_cl),changed_schedule_links=';'.join(touched_sl),
     alternate_relationship=classification,batch=old['primary_batch'],new_scoped_observation=' | '.join(notes) or 'No directly mapped new observation; retain prior exact evidence.',
     current_source_review_leads=leads[old['primary_batch']],current_legacy_test_component= mapping_tests.get(k,'No new exact test mapped'),
     remaining='Full frozen minimum, authorized exact profile, independent case-specific evidence; preserve all scope limits and separate decisions.',
     operational_disposition='HOLD'))
  write(out/'R318-Constitutional-Case-Reconciliation.csv',rows)
  write(out/'R318-Clause-Reconciliation.csv',[dict(clause=k,title=r['title'],canonical_body_sha256=r['canonical_body_sha256'],case_links=r['case_links'],alternate_change='explicit proposal change' if k in changed_clauses else 'not directly changed',operational_disposition='HOLD') for k,r in clauses.items()])
  write(out/'R318-Schedule-Reconciliation.csv',[dict(schedule=k,title=r.get('title',r.get('subject','')),source_row_sha256=sha(json.dumps(r,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()),alternate_change='explicit proposal change' if k in changed_schedules else 'not directly changed',operational_disposition='HOLD') for k,r in schedules.items()])
  result=dict(review=sha(review.read_bytes()),prior=sha(prior.read_bytes()),alternative=sha(alt.read_bytes()),cases=len(rows),clauses=len(clauses),schedules=len(schedules),clause_links=len(clinks),schedule_links=len(slinks),previous_technical=dict(collections.Counter(r['technical_status'] for r in prior_cases.values())),alternate_relationships=dict(collections.Counter(r['alternate_relationship'] for r in rows)),changed_clauses=sorted(changed_clauses),changed_schedules=sorted(changed_schedules),direct_case_definitions=sorted(direct_ids),mapped_native_v2=len(monetary_ids),mapped_capacity=len(capacity_ids),mapped_browser=len(browser_ids),full_operational_dispositions={'HOLD':163},profile='separate frozen and experimental origins; no legal/financial adoption')
  (out/'R318-matrix-verification.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
  print(json.dumps(result,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for n in ['review','prior','initial','alternate','historical','out']:p.add_argument('--'+n,required=True)
 main(p.parse_args())
