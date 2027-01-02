"""Reconcile the exact frozen R3.18 case inventory with prior scoped evidence and current TEST runs.
Never changes constitutional text, grants authority, or auto-promotes operational HOLD.
"""
from zipfile import ZipFile
from pathlib import Path
from hashlib import sha256
import argparse,csv,io,json,collections,datetime
REVIEW='45ea0d04b54b3d5b508b0ac07260f0b73d0cc93fd9afdf2530a89aad5738810d'
PRIOR='7d2488b283bbb9ad91500e04cb7a2e26f4383e0b25b9a84340d560b96e1ffb1b'
EDITION='ec014c285cc6d027032bebac26a2057db791bb56eba25cd7014383c3a7e3b843'
def need(x,label):
    if not x:raise ValueError(label)
def digest(p):
    with p.open('rb') as f:return sha256(f.read()).hexdigest()
def read_csv(z,name):
    return list(csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig'))))
def unique(rows,key):
    d={x[key]:x for x in rows};need(len(d)==len(rows),'duplicate '+key);return d
def write_csv(path,rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def main(a):
    need(digest(a.review)==REVIEW,'wrong exact review')
    need(digest(a.prior)==PRIOR,'wrong prior supplied qualification archive')
    with ZipFile(a.review) as review,ZipFile(a.prior) as prior:
        files=['source/R3.18-unified-acceptance-register.csv','source/R3.18-case-index.csv','source/R3.18-consolidated-clause-register.csv','source/R3.18-clause-case-links.csv','source/R3.18-schedule-case-links.csv','operations/R3.18-case-routes.csv']
        for n in files:need(review.read(n)==prior.read(n),'prior register differs from frozen review '+n)
        manifest=json.loads(review.read('source/R3.18-source-commitments.json'))
        need(sha256(review.read('source/R3.18-source-commitments.json')).hexdigest()==EDITION,'wrong source identity')
        for n,expected in manifest['exact_source_sha256'].items():
            need(sha256(review.read('source/'+n)).hexdigest()==expected,'source text differs '+n)
        exact=unique(read_csv(review,files[0]),'case_id'); index=unique(read_csv(review,files[1]),'case_id')
        clauses=unique(read_csv(review,files[2]),'clause');clinks=read_csv(review,files[3]);slinks=read_csv(review,files[4]);routes=unique(read_csv(review,files[5]),'case_id')
        prior_cases=unique(read_csv(prior,'register/Cases.csv'),'case_id');prior_clauses=unique(read_csv(prior,'register/Clauses.csv'),'identifier')
        schedules=unique(read_csv(prior,'register/Schedules.csv'),'identifier')
        duties=unique(read_csv(prior,'noncase/register.csv'),'reference')
        assertions=unique(read_csv(prior,'register/Assertions.csv'),'assertion_id')
        evidence=unique(read_csv(prior,'register/Evidence-key.csv'),'key')
        need(len(exact)==163 and set(exact)==set(index)==set(routes)==set(prior_cases),'case roster')
        need(len(clauses)==210 and set(clauses)==set(prior_clauses),'clause roster')
        need(all(clauses[k]['canonical_body_sha256']==prior_clauses[k]['exact_body_commitment'] for k in clauses),'clause body commitments')
        need(all(x['binding']=='PASS' and x['full_disposition']=='HOLD' for x in [*prior_clauses.values(),*schedules.values()]),'unexpected full acceptance')
        need(len(schedules)==34 and len(clinks)==2994 and len(slinks)==464,'schedule/link roster')
        need(len(duties)==184 and len(assertions)==1031,'prior duty and assertion roster')
        need(all(r['clause'] in clauses and r['case_id'] in exact for r in clinks),'unresolved clause links')
        # Prior and exact links include Q supplement schedules besides the 34 A schedules.
        need(all(r['case_id'] in exact and r['schedule'] for r in slinks),'unresolved schedule links')
        need(all(x['disposition']=='HOLD' for x in exact.values()) and all(x['full_disposition']=='HOLD' for x in prior_cases.values()),'unrecognized operational decision')
        need(all(x['review_sha256']==REVIEW and x['source_commitment_sha256']==EDITION for x in prior_cases.values()),'prior edition identities')
        for k,x in exact.items():
            old=prior_cases[k]
            need(x['subject']==old['subject'] and x['minimum_demonstration']==old['minimum_demonstration'],'prior minimum differs '+k)
        names=set(prior.namelist())
        pointers={p for x in prior_cases.values() for p in x['evidence_paths'].split(';') if p}
        absent=[p for p in pointers if p not in names and not any(n.startswith(p.rstrip('/')+'/') for n in names)]
        need(not absent,'missing referenced prior evidence')
        prior_tech=collections.Counter(x['technical_status'] for x in prior_cases.values())
        need(prior_tech=={'PASS':12,'HOLD':151},'prior narrow dispositions changed')
        # Exact current H23 evidence is only attached to directly observed components,
        # never treated as satisfaction of a whole case that includes real world conditions.
        current={
          'Q10/02':'Installed H23: exact 10^18 atoms conserved across all 23 heights; no issuance.',
          'Q10/08':'Installed H23: detached independent-process replay and original receipt, historical pre/post membership certificates and durable locks; same administration.',
          'Q10/13':'Installed H23: two exact matching wheel builds, two clean offline installations, installed module hashes; actual launch bootstrap remains unqualified.',
          'Q10/14':'Installed H23: 3-of-4 direct quorum, two-certifier refusal and distinct governance approval, not native-round network liveness.',
          'Q10/19':'Installed H23: H6 ordinary prepared credential recovery, H7 new payment and H8 partial rotation; no second physical device or independent custody.',
          'Q10/20':'Installed H23: H4 original 888-atom receipt found exactly once after recovery, replayed duplicate refused; no actual public browser lost-response journey.',
          'Q10/21':'Installed H23: H4/H7/H23 certified TEST receipts, exact monetary conservation; no public admission.',
          'Q10/22':'Installed H23: detached fresh installed reader, no independent browser or external trust anchor.',
          'R3.1/F09':'Installed H23: two newly sponsored distinct TEST identities including an agent-labelled participant; real scoped agent concurrency/budget and independent user acceptance remain open.',
          'R312-05':'Installed H23: H20 first ordinary Governor body, B retired, H22 consented validator member change; accrued-claim handover separate prior exercise.',
          'R312-11':'Installed H23: local participant enrollment, native recovery and seven Wasm asset operations; complete installed parity and independent actors not established.',
          'R315-06':'Installed H23: deterministic new research wheel and integrated history; production admission, notice, independent field operation and native-round qualification not established.',
          'Q10/09':'Installed H23: local durable locks/recovery and retired signer refusal; copied still-valid key exclusion and independent physical control unproven.',
          'Q10/15':'Installed H23: validator/witness stopped and caught up, direct quorum refusal; native round partition/view-change not yet proven.',
          'Q10/24':'Installed H23: receipt preserved across native member handoff and local restarts; no independent infrastructure replacement.',
        }
        # Attach only directly named bounded observations, and only when the
        # corresponding fresh run completed successfully. Never auto-PASS a case.
        scoped={}
        def observed(test, mapping):
            p=a.cycle/(test+'.result')
            if p.is_file() and p.read_text().strip()==test+'\t0':
                for k,note in mapping.items(): scoped.setdefault(k,[]).append(note)
        observed('five-allocations',{'Q10/01':'Fresh five distinct opening allocations and policy checks; exact arithmetic.','R312-07':'Fresh five policy checks; separate local recovery, not independent simultaneous loss.'})
        observed('founder-continuity',{'R313-03':'Fresh isolated continuity after founding expiry, local actors.','R312-10':'Fresh continuity refusal and recovery exercises under synthetic evidence.'})
        observed('structural-restoration',{'R315-03':'Fresh structural seat count, alternates, return and voting scenarios.','R317-01':'Fresh reviewer restoration and partial capacity cases; no real independence.'})
        observed('termination',{'R314-04':'Fresh isolated termination/refusal with preserved claims; no external counterparties.','R315-02':'Fresh local recurring/termination settlement.'})
        observed('matched-methods',{'R314-09':'Fresh matched local authorization method comparison; human burden unobserved.','R313-08':'Fresh matched workload records, not actual independent human effort.'})
        observed('opening-boundaries',{'R316-01':'Fresh exact opening boundary examples with synthetic approved actor roles.','R313-02':'Fresh opening and separate prior-book checks; actual independent examination unproven.'})
        observed('complete-founder-loss-retry',{'R312-06':'Fresh isolated Founder access-loss and accepted contingency scenarios; real identity/custody unproven.','R3.1/F03':'Fresh local complete personal credential-loss rehearsal, not real independent restoration.'})
        observed('reviewer-restoration',{'R317-01':'Fresh reviewer restoration during and after founding capacity; no independent humans or operative authority.'})
        observed('protective-hold',{'R313-07':'Fresh isolated contested claims and protective-hold pathways.'})
        observed('contested-distributions',{'R316-02':'Fresh isolated contested-distribution protective holds and lawful resumption.'})
        observed('native-round-regressions',{'Q10/15':'Separate distributed-round split/lock qualification, not composed R3.18 runtime.'})
        if (a.cycle/'detached-forever-probe.result').is_file():
            observed('detached-forever-probe',{'R314-07':'77-block separate lifecycle, three actual activations in finite evidence VM, exhausted admission at one pair; unrelated owner payment continued. Machinery replacement still missing.','R315-06':'Three tested successive procedure activations; 18.13 interpreter replacement not implemented, so continued unlimited evolution unqualified.','Q10/06':'Historical and successor verification states independently replayed inside the bounded rule.'})
        rows=[]
        for k,x in exact.items():
            old=prior_cases[k]
            rows.append(dict(case_id=k,subject=x['subject'],schedule=x['schedule'],required_minimum=x['minimum_demonstration'],
              prior_scoped_technical=old['technical_status'],prior_limit=old['scope_or_gap'],accountable_capacity=old['accountable'],
              prior_evidence_keys=old['evidence_keys'],prior_evidence_paths=old['evidence_paths'],
              current_H23_observation=current.get(k,'No new specifically mapped H23 observation; preserve previous scoped qualification.'),this_cycle_scoped_observations=' | '.join(scoped.get(k,[])) or 'No additional specifically mapped fresh observation in this cycle.',full_operational_disposition='HOLD',
              reopen='Any changes to the exact edition, authority, dependencies, implementation, origin, administration or evidence; independent field acceptance required.'))
        a.output.mkdir(parents=True,exist_ok=True)
        write_csv(a.output/'Perpetual-R318-Case-Register.csv',rows)
        # Retain existing records, no fabricated new requirements.
        write_csv(a.output/'Inherited-noncase-duties.csv',list(duties.values()))
        results={}
        for p in sorted(a.cycle.glob('*.result')):
            label,code=p.read_text().strip().split('\t');results[label]={'exit':int(code),'log_sha256':digest(a.cycle/f'{label}.log')}
        result={'review_sha256':REVIEW,'source_commitment':EDITION,'prior_dossier_sha256':PRIOR,
          'clauses':len(clauses),'schedules':len(schedules),'cases':len(exact),'clause_links':len(clinks),'schedule_links':len(slinks),
          'prior_assertions':len(assertions),'noncase_duties':len(duties),'prior_evidence_keys':len(evidence),'prior_evidence_paths_resolved':len(pointers),
          'prior_technical':dict(prior_tech),'current_H23_cases_with_scoped_observations':len(current),'current_cycle_cases_with_scoped_observations':len(scoped),
          'operational_dispositions':{'HOLD':len(rows)},'current_test_executions':results,
          'scope':'Register identities verified; observations retain exact scope. No full operational case accepted by inference; no financial activation or constitutional adoption.'}
        (a.output/'Perpetual-R318-Verification.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for x in ['review','prior','cycle','output']:p.add_argument('--'+x,type=Path,required=True)
    main(p.parse_args())
