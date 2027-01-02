"""Reconcile every frozen case to proposed third text and actual scoped evidence.
No new case IDs, no adoption, no inherited PASS. No ledger records or beneficiary details.
"""
import argparse,csv,json,hashlib,collections,zipfile,io
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
def csvread(p):
 with p.open(encoding='utf-8') as f:return list(csv.DictReader(f))
STRATEGIC={
'Q10/01':('Two independent-origin zero/nonzero generic opening fixtures reconstruct fixed personal entry and exact admitted opening.','Actual prospective approved schedule, owner-consent and custody, complete production-equivalent opening not established.'),
'Q10/02':('Lifetime and purpose/exposure accounting; matched existing vs residual direct award, conditional earning and settlement, duplicate refusal.','Frozen zero-new-issuance expectation remains incompatible; third successor needs exact destruction, cancellation, recovery, all-effect integrated test.'),
'Q10/03':('Exact synthetic prior instrument and distinct approvals; untrusted profile and false frozen-adoption marker refused.','Actual competent prior authority and constitutional text not attached to one operational profile.'),
'Q10/04':('Earned claim remains protected across expiry; fresh first operative G with prior role approval.','Full adopted succession and contingency book absent.'),
'Q10/08':('Detached keyless native replay of both signed test profiles scoped to strategic v2.','Cross-technology and actual separately controlled trust/custody remain unqualified.'),
'Q10/20':('Duplicate earned settlement, duplicate direct award, same lot reuse refused.','Public user receipt recovery not part of strategic history.'),
'Q10/21':('Direct award and once-only earned service settlement certified on synthetic origins.','Independent public participation and actual service value absent.'),
'Q10/23':('Strategic profile isolated, ordinary wire selector and untrusted profile refusal; no real activation.','End-to-end cross-profile and public opening controls still unqualified.'),
'R32-09':('Existing funds match and necessary residual, gross exposure ceilings, held claim; distinct synthetic evidence.','Actual service costs, downside funding, real counterparty default and qualified exit.'),
'R33-02':('Exact mandate expiration, wrong predecessor, residual and exposure safeguards.','Full recurring/concurrent scopes, external authority, service costs and recovery.'),
'R34-06':('Exact signed order and distinct strategic/recipient/payee/reviewer approvals.','Reusable standing authorization under actual constitution not exercised.'),
'R36-01':('Existing resource precedence and noncreation comparison.','Real matched outcomes and current complete costs not established.'),
'R36-02':('Separate direct award and earned compensation; no pretending an award is an earned service.','Actual strategic and productive necessity, independent outcomes, external economic rights.'),
'R36-03':('Protected earned effect across B, no double payment; matches and residual ceiling.','Actual funded downside/real recovery independent custody.'),
'R37-01':('Separately signed instrument with zero governors at opening; explicit first G route in synthetic profile.','Frozen complete book, genuinely competent prior authority and independent acceptance absent.'),
'R37-02':('Zero governor and partial appointment before first operative G; synthetic role controls.','Actual statutory distinct F/B capacity and complete book not composed.'),
'R37-03':('Formal separation of Founder assent, participant acceptance and review on signed synthetic orders.','Actual preexisting authority and independent review absent.'),
'R37-04':('Bounded first appointment enrollment; no automatic subsequent role authority.','Permanent additive appointment and full governing native roster not established.'),
'R37-05':('No fresh governor quorum refusal; retired B cannot revive.','Contested authority, general roster epochs and recovery absent.'),
'R37-06':('Explicit first governor quorum certifies retirement; old route and Founder-alone acts refused.','Full actual chartered B/Gap/first-G transition and coverage not composed.'),
'R37-07':('Covered prior earned settlement surviving retirement under preexisting instruction; no fresh unauthorized award.','Ordinary delegated operation under actual absent Founder and next-day field conditions.'),
'R38-01':('Separate synthetic prior instrument and appointment scopes.','Actual authenticated founding authority, real roles and consent.'),
'R38-05':('Synthetic distinct role and review checks; insufficient endorsements refused.','No external beneficial-control or actual independently controlled operator proof.'),
'R310-02':('Scoped founding mandate, appointments, first-G retirement and postretirement authority checks.','Actual Article21 and complete first book not composed.'),
'R312-01':('Unsupported frozen-R3.18 assertion refused; separate distinct strategic origin.','Exact third text/adoption and production-equivalent profile selection still absent.'),
'R312-02':('Zero G founding synthetic mandate with separate strategic capacity and reviews.','Genuine F/B roles and existing constitutional control not enrolled together.'),
'R312-03':('Two scoped opening variants; optional admitted opening and later direct/conditional matched effects.','Frozen five allocations vs third proposal distinct; full production-equivalent intent/authority not tested.'),
'R312-04':('Certified synthetic appointment and assent before first operative G.','Actual admitted authority coverage, custody and independent field operation.'),
'R312-05':('Fresh affirmative G quorum and review on transition; no revival of B.','Complete native constitutional roster, expiry, first-book and pending case interplay absent.'),
'R312-06':('Synthetic expiry and retained earned obligation only.','Complete Founder credential loss and authenticated prior complete book absent.'),
'R312-07':('Actual role restrictions and exact purpose/holding accounting on signed test histories.','No simultaneous five-custodian/Founder/Governor loss, authorized recovery or complete current rights restoration.'),
'R312-10':('Expired mandate and no revival refusal, retained obligation.','Actual separately enrolled recovery exhaustion and external custody.'),
'R313-03':('Expired B prevents new awards and prior earned claim held/settled only under retained lawful scoped instruction.','Complete valid chartered coverage through gap and first G not composed.'),
'R313-04':('Fresh affirmative Governor quorum and prior synthetic approvals.','Actual lawful appointment readiness, eligibility, consent and independently controlled authority.'),
'R313-07':('Synthetic held earned payment refusal; valid settlement and exact rights preserved.','Actual independent dispute, remedy and legal case review absent.'),
'R314-02':('Separate direct strategic and conditional reserve/earn/settle state transitions.','No general recurring or standing order authority.'),
'R314-03':('Unique lot, gross exposure and necessary residual checks; duplicate approval routes refused.','Actual authorized recurring grants and complete external funding remain unqualified.'),
'R314-04':('Authority retirement and no automatic revival of old mandate.','No full recurring renewal, cancellation/conflict or general authority invalidation composition.'),
'R314-05':('Preserves prior earned obligation across B retirement and disallows fresh awards under retired mandate.','Actual full authority-handoff and contested obligations with recovery must be exercised.'),
'R315-01':('Distinct signed scope and conditional commitment, no award-to-earned-lot substitution.','General recurring grant and covered payment authority absent.'),
'R315-02':('Once-only settlement and distinct direct award, no lot re-use.','Exact split installment/interrupt/handoff case remains separate; third rules require renewed full test.'),
'R315-03':('First synthetic G quorum and old authority refusal.','Frozen structural vacancy calculation, dual panels, real notice/return/available capacity not part of strategic v2.'),
'R316-01':('Exact fixed personal opening and separate optional synthetic opening, no false frozen assertion.','Third text selection vs frozen/C1 records and actual lawful owner rights still HOLD.'),
'R316-02':('Synthetic held earned payment refusal; not full contested distribution pathway.','Real dispute evidence, disinterested reviewers, alternate route and lawful resumption.'),
'R317-01':('Existing profile demonstrates limited synthetic role controls, not reviewer restoration.','Actual pre-first-G separately constituted panel restoration, permanent vacancies, fresh capacities and notice entirely unqualified.')
}
p=argparse.ArgumentParser();p.add_argument('--frozen-matrix',type=Path,required=True);p.add_argument('--third',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
rows=csvread(a.frozen_matrix);assert len(rows)==163 and len({r['case_id'] for r in rows})==163
assert all(r['operational_disposition']=='HOLD' for r in rows)
third=json.loads(a.third.read_bytes());assert third['status'].startswith('THIRD PROSPECTIVE') and len(third['changes'])==45
case_variants={r['section']:r for r in third['changes'] if r['source_path'].startswith('source/04') and ('/' in r['section'] or r['section'].startswith('R'))}
results=[]
for r in rows:
 k=r['case_id'];v=case_variants.get(k)
 obs,limit=STRATEGIC.get(k,('No directly mapped strategic v2 observation; preserve earlier scoped evidence.','Full frozen case minimum remains independently unqualified on the exact selected successor.'))
 results.append(dict(case_id=k,subject=r['subject'],original_frozen_minimum=r['frozen_minimum'],frozen_row_sha256=r['frozen_row_sha256'],references=r['references'],
 original_operational_disposition='HOLD',prior_scoped_technical=r['prior_technical'],earlier_limit=r['prior_limit'],
 historic_H16=r['historical_H16_observation'],historic_H23=r['historical_H23_observation'],
 existing_necessity_capacity_browser=r['new_scoped_observation'],third_relationship=r['alternate_relationship'],
 third_replacement_fragment_EN=v['en'] if v else '',third_replacement_fragment_FR=v['fr'] if v else '',
 strategic_v2_scoped_observation=obs,strategic_v2_remaining=limit,
 evidence_scope='isolated 5c0edbde strategic v2 or independently retained older origins; no actual disclosed financial or beneficiary record',
 implementation_leads=r['current_source_review_leads'],third_operational_disposition='HOLD'))
a.out.mkdir(exist_ok=True,parents=True)
with (a.out/'THIRD-163-CASE-RECONCILIATION.csv').open('w',encoding='utf-8',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
out=dict(cases=len(results),distinct_cases=len({r['case_id'] for r in results}),third_replacement_case_fragments=len(case_variants),strategic_scoped_mappings=len(STRATEGIC),known_original_technical=dict(collections.Counter(r['prior_scoped_technical'] for r in results)),original_operational={'HOLD':163},third_operational={'HOLD':163},third_draft_sha256=sha(a.third.read_bytes()),original_matrix_sha256=sha(a.frozen_matrix.read_bytes()),scope='retains every historical expectation; replacement fragments do not supersede original case definitions; all actual authority, composition and case-specific acceptance remain independently held')
(a.out/'third-matrix-verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out,indent=2))
