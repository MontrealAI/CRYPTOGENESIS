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
            need(completions<=min(eligible,attempted),'IMPOSSIBLE_COMPLETION_COUNT')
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
    last={}
    result={(t,l):Counter() for t in TRIALS for l in ('en','fr')}
    for r in records:
        t=r['trial']
        need(t in TRIALS,'UNKNOWN_TRIAL')
        if r.get('observation') in ('','UNOBSERVED') and not r.get('item_id','').strip():
            continue
        language=r['language'].lower().split('-')[0]
        need(language in ('en','fr'),'UNKNOWN_LANGUAGE')
        bucket=result[t,language]
        if r.get('participant_or_proxy','').strip().lower() not in ('participant','human'):
            bucket['excluded_or_proxy']+=1
            continue
        item=r.get('item_id','').strip()
        attempt=r.get('attempt_id','').strip()
        # The matched item survives a device or session change. An incomplete
        # observation without a matched item stays local to its session.
        session=r['session_code'].strip()
        batch=r.get('matched_workload_id','').strip()
        scope=(t,language,r['variant'].strip(),batch,r.get('method','').strip(),
               r.get('interface_variant','').strip(),item,'' if item and batch else session)
        k=(*scope,attempt)
        if item:
            bucket['assigned_items']+=int(scope not in last)
            if not attempt:
                need(scope not in last and not r.get('first_attempt'),'MISSING_ATTEMPT_ID')
                last[scope]=''
                bucket['unattempted']+=1
                continue
            previous=r.get('prior_attempt_id','').strip()
            need(previous==last.get(scope,'') and attempt!=previous,'BROKEN_ATTEMPT_CHAIN')
            first=r['first_attempt'].strip().lower()
            need(first in (('no','non','0','false') if previous else ('yes','oui','1','true')),
                 'FIRST_RESULT_CHANGED')
            if last.get(scope) == '':bucket['unattempted']-=1
            last[scope]=attempt
        need(k not in seen and session,'DUPLICATE_OR_MISSING_SESSION')
        seen.add(k)
        adverse=('critical_misunderstanding','harmful_error','false_success')
        critical=any(r.get(name,'').strip().lower() in ('yes','oui','1','true') for name in adverse)
        if critical:
            bucket['critical_outcome']+=1
        fields=('item_id','attempt_id','matched_workload_id','first_action','interface_variant','method',
                'first_answer_or_redacted_ref','help_required','help_given','device','consent_scope','edition','origin','installed_build','reviewer','first_attempt',
                'critical_misunderstanding','unassisted_completion','harmful_error','false_success',
                'verified_state_ref','independently_reported_discrepancy')
        if not all(r.get(f,'').strip() for f in fields):
            bucket['incomplete']+=1
            continue
        def flag(name):
            v=r[name].strip().lower()
            need(v in ('yes','no','true','false','1','0','oui','non'),'INVALID_FLAG')
            return v in ('yes','true','1','oui')
        for name in adverse:
            flag(name)
        unassisted=flag('unassisted_completion')
        if not flag('first_attempt'):
            bucket['follow_up']+=1
            continue
        bucket['first_attempts']+=1
        def help_flag(field):
            return r[field].strip().lower() not in ('no','non','false','0','none','aucune','aucun')
        if unassisted and (help_flag('help_given') or help_flag('help_required')):
            bucket['assistance_discrepancy']+=1
            continue
        if not critical and unassisted:
            bucket['reported_unassisted']+=1
    return [dict(trial=t,language=l,counts=dict(c),status='FAIL' if c['critical_outcome'] else 'HOLD',
                 reason='CRITICAL_OUTCOME' if c['critical_outcome'] else
                 'INDEPENDENT_DISPOSITION_REQUIRED' if c['first_attempts'] else 'UNOBSERVED_OR_INCOMPLETE')
            for (t,l),c in result.items()]


def compare(work, outcomes):
    """Keep presentation, authorization and period separate. Never infer a reviewer."""
    variants={}
    fields=('method','matched_workload_id','interface_variant','variant')
    key=lambda r:tuple(r.get(f,'').strip() for f in fields)
    for item in outcomes:
        k=key(item)
        need(k[0] in METHODS,'UNKNOWN_METHOD')
        period=item.get('observation_period','').strip()
        need((*k,period) not in variants,'DUPLICATE_PERIOD')
        variants[(*k,period)]=item
    groups=defaultdict(list)
    for row in work:
        periods=[v for v in variants if v[:-1]==key(row)]
        if len(periods)>1 or row.get('observation_scope','').strip():
            periods=[v for v in periods if row.get('observation_scope','').strip()==v[-1]]
        need(len(periods)==1,'UNMATCHED_OR_AMBIGUOUS_WORK')
        groups[periods[0]].append(row)
    results=[]
    for k,o in variants.items():
        # Redacted output. No subject, role-holder or source record identifiers.
        r=dict(method=k[0],group=len(results)+1,contacts=None,by_role=None,status='HOLD',reason='INCOMPLETE_OBSERVATIONS',person_minutes=None,
               timely_fraction=None,minutes_per_completion=None,cost_by_unit_period=None)
        results.append(r)
        if any(number(o.get(f),count=True) for f in ('duplicate_effects','false_finality','other_critical_errors')):
            r.update(status='FAIL',reason='CRITICAL_OUTCOME')
            continue
        counts=[number(o.get(f),count=True) for f in ('assigned_work_items','attempted_work_items',
            'unattempted_items','eligible_items','attempted_eligible_items','unresolved_eligibility',
            'correct_timely_completions')]
        if None in counts or not all(k):
            continue
        assigned,attempted,missed,eligible,tried,unknown,done=counts
        need(attempted+missed==assigned and eligible+unknown<=assigned and
             done<=tried<=min(attempted,eligible) and eligible-tried<=missed,'IMPOSSIBLE_DEMAND')
        r.update(assigned=int(assigned),unattempted=int(missed),eligible=int(eligible),
                 unresolved=int(unknown),on_time=int(done),
                 timely_fraction=str(done/eligible) if eligible and not unknown else None)
        time=Decimal(0)
        costs=defaultdict(Decimal)
        role_minutes=defaultdict(Decimal)
        contact_fields=('required_routine_founder_contacts','strategic_or_exception_contacts',
                        'observed_assistance_contacts','duplicate_alerts')
        contacts={field:Decimal(0) for field in contact_fields}
        activities=set()
        shared=set()
        complete=bool(groups[k])
        def timed(row):
            # A second cost unit can precede the work row in any export.
            values=[number(row.get(p+'_minutes')) for p in PHASES]
            entered=sum(v is not None for v in values)
            contacts=sum(bool(row.get(f,'').strip()) for f in contact_fields)
            return (any(values),entered,contacts)
        for row in sorted(groups[k],key=timed,reverse=True):
            ident=row.get('activity_ref','').strip()
            values=[number(row.get(p+'_minutes')) for p in PHASES]
            if ident and ident in activities:
                need(all(number(row.get(f),count=True) in (None,0) for f in contact_fields),'DUPLICATE_CONTACT')
                need(all(v in (None,0) for v in values),'DUPLICATE_ACTIVITY')
            else:
                if not ident or None in values or not row.get('role','').strip():
                    complete=False
                activities.add(ident)
                minutes=sum(v for v in values if v is not None)
                time+=minutes
                role=row.get('role')
                role_minutes[role if role in ROLES else 'other']+=minutes
                for field in contact_fields:
                    n=number(row.get(field),count=True)
                    if n is None:contacts[field]=None
                    elif contacts[field] is not None:contacts[field]+=n
            share=row.get('shared_cost_ref','').strip()
            amts=[number(row.get(f)) for f in ('one_off_external_cost','recurring_external_cost')]
            unit,period=row.get('unit','').strip(),row.get('cost_period','').strip()
            if any(amts):
                need(unit and period,'MISSING_UNIT_OR_PERIOD')
                if share:
                    need((share,unit,period) not in shared,'DUPLICATE_SHARED_COST')
                    shared.add((share,unit,period))
            if None in amts or not unit or not period:complete=False
            else:costs[unit,period]+=sum(amts)
        if groups[k]:
            r['contacts']={f:int(n) if n is not None else None for f,n in contacts.items()}
        if not complete:continue
        stated=number(o.get('total_person_minutes'))
        need(stated is None or stated==time,'PERSON_TIME_DISAGREEMENT')
        r.update(person_minutes=str(time),by_role={f:str(n) for f,n in role_minutes.items()},
                 minutes_per_completion=str(time/done) if done else None,
                 cost_by_unit_period=[dict(unit=u,period=p,total=str(total),
                     per_completion=str(total/done) if done else None) for (u,p),total in sorted(costs.items())],
                 reason='INDEPENDENT_DISPOSITION_REQUIRED')
    return results


def main(folder):
    work,out=rows(folder/'Workload-comparison.csv'),rows(folder/'Workload-outcomes.csv')
    current=bool(out and 'assigned_work_items' in out[0])
    return dict(scope='redacted aggregate only',authority=None,
        workload=compare(work,out) if current else measure(work,out),
        journeys=observe(rows(folder/'Observation-record.csv')))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    print(json.dumps(main(ap.parse_args().folder),indent=2))
