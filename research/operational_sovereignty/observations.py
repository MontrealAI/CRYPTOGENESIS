"""Offline assessment of redacted observation and workload sheets. No signing or networking.

Only categorical results and aggregates leave the process. A complete spreadsheet
cannot authenticate its submitter or prove that an independent trial took place.
"""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path

METHODS = ('individual approval','exact advance order','standing grant')
ROLES = ('Founder','Governor','independent reviewer','custodian','operator',
         'participant or claimant','witness or ratifier','support or other affected role')
PHASES = ('setup','advance_order','other_approval','routine','intervention',
          'assistance','recovery','renewal','exit')
TRIALS = tuple(f'T{n:02}' for n in range(1,21))


def need(condition, message):
    if not condition:
        raise ValueError(message)


def rows(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f)
        need(r.fieldnames and len(set(r.fieldnames))==len(r.fieldnames),'DUPLICATE_COLUMN')
        data=list(r)
        need(all(None not in x and None not in x.values() for x in data),'INCOMPLETE_ROW')
        return data


def number(value, *, count=False):
    """A blank answer can never be converted to a zero."""
    if value is None or value.strip()=='':
        return None
    try:
        n=Decimal(value)
    except InvalidOperation as exc:
        raise ValueError('BAD_NUMBER') from exc
    need(n.is_finite() and n>=0 and n.adjusted()<=24 and (not count or int(n)==n),'INVALID_MEASUREMENT')
    return n


def measure(work, outcomes):
    totals={}
    for item in outcomes:
        k=item['method']
        need(k in METHODS and k not in totals,'DUPLICATE_OR_UNKNOWN_METHOD')
        totals[k]=item
    records=defaultdict(dict)
    for item in work:
        k,r=item['method'],item['role']
        need(k in METHODS and r in ROLES and r not in records[k],'DUPLICATE_OR_UNKNOWN_ROLE')
        records[k][r]=item
    answers={}
    for k in METHODS:
        result=answers[k]=dict(status='HOLD',person_minutes=None,minutes_per_completion=None)
        outcome=totals.get(k,{})
        harms=[number(outcome.get(f),count=True) for f in
               ('duplicate_effects','false_finality','other_critical_errors')]
        if any(h for h in harms):
            result.update(status='FAIL',reason='CRITICAL_OUTCOME')
            continue
        if k not in totals or set(records[k])!=set(ROLES):
            result['reason']='INCOMPLETE_SCOPE'
            continue
        outcome=totals[k]
        items=records[k]
        scope=outcome.get('matched_workload_id')
        phase_values=[[number(s.get(p+'_minutes')) for p in PHASES] for s in items.values()]
        completions=number(outcome.get('correct_timely_completions'),count=True)
        founder=number(items['Founder'].get('required_routine_founder_contacts'),count=True)
        if (any(None in x for x in phase_values) or completions is None or founder is None
                or not scope or any(x.get('matched_workload_id')!=scope for x in items.values())):
            result['reason']='INCOMPLETE_OBSERVATIONS'
            continue
        total=sum(sum(x) for x in phase_values)
        stated=number(outcome.get('total_person_minutes'))
        need(stated is None or stated==total,'PERSON_TIME_DISAGREEMENT')
        attempted=number(outcome.get('attempted_work_items'),count=True)
        eligible=number(outcome.get('eligible_items'),count=True)
        if attempted is not None and eligible is not None:
            need(completions<=eligible<=attempted,'IMPOSSIBLE_COMPLETION_COUNT')
        result.update(person_minutes=str(total),routine_founder_contacts=int(founder),
                      minutes_per_completion=str(total/completions) if completions else None,
                      by_role={role:str(sum(values)) for role,values in zip(items,phase_values)})
        if None in harms or not completions or not outcome.get('independent_review') or not outcome.get('equivalent_safeguards_evidence'):
            result['reason']='OUTCOME_OR_REVIEW_MISSING'
        else:
            result['reason']='REVIEW_REPORTED_VALUES_AND_ACTUAL_EQUIVALENCE'
    return answers


def observe(records):
    seen=set()
    result={(t,l):Counter() for t in TRIALS for l in ('en','fr')}
    for r in records:
        t=r['trial']
        need(t in TRIALS,'UNKNOWN_TRIAL')
        if r.get('observation') in ('','UNOBSERVED'):
            continue
        language=r['language'].lower().split('-')[0]
        need(language in ('en','fr'),'UNKNOWN_LANGUAGE')
        bucket=result[t,language]
        if r.get('participant_or_proxy','').strip().lower() not in ('participant','human'):
            bucket['excluded_or_proxy']+=1
            continue
        k=(t,r['session_code'],language,r['variant'])
        need(k not in seen and k[1],'DUPLICATE_OR_MISSING_SESSION')
        seen.add(k)
        critical=any(r.get(name,'').strip().lower() in ('yes','oui','1','true')
                     for name in ('critical_misunderstanding','harmful_error','false_success'))
        if critical:
            bucket['critical_outcome']+=1
        fields=('device','consent_scope','edition','origin','installed_build','reviewer','first_attempt',
                'critical_misunderstanding','unassisted_completion','harmful_error','false_success',
                'verified_state_ref','independently_reported_discrepancy')
        if not all(r.get(f,'').strip() for f in fields):
            bucket['incomplete']+=1
            continue
        def flag(name):
            v=r[name].strip().lower()
            need(v in ('yes','no','true','false','1','0','oui','non'),'INVALID_FLAG')
            return v in ('yes','true','1','oui')
        if not flag('first_attempt'):
            bucket['follow_up']+=1
            continue
        bucket['first_attempts']+=1
        if not any(flag(k) for k in ('critical_misunderstanding','harmful_error','false_success')) and flag('unassisted_completion'):
            bucket['reported_unassisted']+=1
    return [dict(trial=t,language=l,counts=dict(c),status='FAIL' if c['critical_outcome'] else 'HOLD',
                 reason='CRITICAL_OUTCOME' if c['critical_outcome'] else
                 'INDEPENDENT_DISPOSITION_REQUIRED' if c['first_attempts'] else 'UNOBSERVED_OR_INCOMPLETE')
            for (t,l),c in result.items()]


def main(folder):
    return dict(scope='redacted aggregate only',authority=None,workload=measure(
        rows(folder/'Workload-comparison.csv'),rows(folder/'Workload-outcomes.csv')),
        journeys=observe(rows(folder/'Observation-record.csv')))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    print(json.dumps(main(ap.parse_args().folder),indent=2))
