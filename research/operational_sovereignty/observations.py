"""Offline assessment of redacted observation and workload sheets. No signing or networking.

Only categorical results and aggregates leave the process. A complete spreadsheet
cannot authenticate its submitter or prove that an independent trial took place.
"""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal, InvalidOperation
from datetime import datetime
import json
from pathlib import Path

METHODS = ('individual approval','exact advance order','standing grant')
ROLES = ('Founder','Governor','independent reviewer','custodian','operator',
         'participant or claimant','witness or ratifier','support or other affected role')
PHASES = ('setup','advance_order','other_approval','routine','intervention',
          'assistance','recovery','renewal','exit')
CONTACTS = ('required_routine_founder_contacts','strategic_or_exception_contacts',
            'observed_assistance_contacts','duplicate_alerts')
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


def indicator(record,name):
    """Optional study fields may be absent in older sheets or genuinely unknown."""
    value=record.get(name,'').strip().lower()
    if value in ('yes','oui','1','true'):
        return True
    if value in ('no','non','0','false'):
        return False
    return None


def reported_deadline(record):
    """Compare only timestamps with an explicit offset. Never infer a deadline."""
    def instant(field):
        value=record.get(field,'').strip()
        if not value:
            return None
        try:
            stamp=datetime.fromisoformat(value.removesuffix('Z')+'+00:00' if value.endswith('Z') else value)
        except ValueError as exc:
            raise ValueError('INVALID_TIME') from exc
        need(stamp.tzinfo is not None,'MISSING_OFFSET')
        return stamp
    due,completed=instant('due_utc'),instant('completion_utc')
    return None if due is None or completed is None else completed<=due


def observe(records):
    seen=set()
    last={}
    origin={}
    timely=set()
    timing=defaultdict(lambda:defaultdict(list))
    result={(t,l):Counter() for t in TRIALS for l in ('en','fr')}
    for r in records:
        t=r['trial']
        need(t in TRIALS,'UNKNOWN_TRIAL')
        if r.get('observation') in ('','UNOBSERVED') and not any(
                v.strip() for k,v in r.items() if k not in ('trial','observation')):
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
        adverse=('critical_misunderstanding','harmful_error','false_success')
        critical=any(indicator(r,name) for name in (*adverse,'first_critical_error'))
        if critical:
            bucket['critical_outcome']+=1
        if item:
            if 'eligible' in r and scope not in last:
                state=indicator(r,'eligible')
                bucket[{True:'eligible_assigned',False:'ineligible_assigned',
                        None:'eligibility_unknown'}[state]]+=1
            channel=r.get('origin','').strip()
            if channel and origin.setdefault(scope,channel)!=channel:
                bucket['origin_discrepancy']+=1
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
        for field in ('first_action_seconds','recovery_seconds','correction_seconds','elapsed_seconds'):
            seconds=number(r.get(field))
            if seconds is not None and (field!='first_action_seconds' or indicator(r,'first_attempt')):
                timing[t,language][field].append(seconds)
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
        if 'correct_and_timely' in r:
            on_time=reported_deadline(r)
            if indicator(r,'correct_and_timely'):
                supported=(indicator(r,'eligible') and indicator(r,'independent_correctness')
                           and on_time and not critical and r['origin'].strip()==origin.get(scope)
                           and r.get('eligibility_basis_ref','').strip())
                if not supported:
                    bucket['unconfirmed_completion']+=1
                elif scope not in timely:
                    bucket['reported_correct_timely_items']+=1
                    timely.add(scope)
            elif on_time is False:
                bucket['late_attempts']+=1
        if not flag('first_attempt'):
            bucket['follow_up']+=1
            continue
        bucket['first_attempts']+=1
        def help_flag(field):
            return r[field].strip().lower() not in ('no','non','false','0','none','aucune','aucun')
        if help_flag('help_given') or help_flag('help_required'):
            bucket['assistance_reported']+=1
            if unassisted:
                bucket['assistance_discrepancy']+=1
            continue
        if not critical and unassisted:
            bucket['reported_unassisted']+=1
            if indicator(r,'first_action_correct') and indicator(r,'first_critical_error') is False:
                bucket['reported_correct_first_actions']+=1
    output=[]
    for (t,l),c in result.items():
        entry=dict(trial=t,language=l,counts=dict(c),status='FAIL' if c['critical_outcome'] else 'HOLD',
                   reason='CRITICAL_OUTCOME' if c['critical_outcome'] else
                   'INDEPENDENT_DISPOSITION_REQUIRED' if c['first_attempts'] else 'UNOBSERVED_OR_INCOMPLETE')
        if (t,l) in timing:
            entry['reported_times']={key:dict(samples=len(values),total=str(sum(values)))
                                     for key,values in timing[t,l].items()}
        output.append(entry)
    return output


def observed_sum(values):
    values=list(values)
    return None if not values or None in values else sum(values,Decimal(0))


def as_text(n):
    return None if n is None else str(n)


def rate(total,denominator):
    return str(total/denominator) if total is not None and denominator else None


def workload_items(items):
    """Separate attributable effort from monetary lines, regardless of CSV order."""
    contacts=CONTACTS
    spend=('one_off_external_cost','recurring_external_cost')
    costs=defaultdict(list)
    activities=defaultdict(list)
    shared=set()
    complete=True
    missing_costs=0
    # The aggregate worksheet has one pre-deduplicated line for each role.
    # Detailed logs can split currencies or stages and use activity references.
    aggregated=(len(items)==len(ROLES) and {row.get('role') for row in items}==set(ROLES)
                and not any(row.get('activity_ref','').strip() for row in items))
    for row in items:
        ref=row['role'] if aggregated else row.get('activity_ref','').strip()
        if not ref:
            complete=False
        values=[number(row.get(p+'_minutes')) for p in PHASES]
        counts=[number(row.get(f),count=True) for f in contacts]
        role=row.get('role','').strip()
        if ref:
            activities[ref].append((role,values,counts))
        amounts=[number(row.get(f)) for f in spend]
        unit,period=row.get('unit','').strip(),row.get('cost_period','').strip()
        if not unit or not period:
            need(not any(amounts),'MISSING_UNIT_OR_PERIOD')
            missing_costs+=1
            continue
        share=row.get('shared_cost_ref','').strip()
        if share and any(amounts):
            need((share,unit,period) not in shared,'DUPLICATE_SHARED_COST')
            shared.add((share,unit,period))
        missing_costs+=int(None in amounts)
        costs[unit,period].append(amounts)
    entries=[]
    for lines in activities.values():
        # A separate cost line may omit effort or repeat explicit zeroes.
        # An identifier denotes one person's activity across roles.
        need(sum(any(values) for _,values,_ in lines)<=1,'DUPLICATE_ACTIVITY')
        need(sum(any(counts) for _,_,counts in lines)<=1,'DUPLICATE_CONTACT')
        effort=[line for line in lines if any(line[1])]
        if not effort:
            effort=[line for line in lines if None not in line[1]]
        if not effort:
            effort=[max(lines,key=lambda x:sum(v is not None for v in x[1]))]
        role,values,_=effort[0]
        actual=[c for _,_,c in lines if any(c)]
        counts=actual[0] if actual else [
            next((c[i] for _,_,c in lines if c[i] is not None),None)
            for i in range(len(contacts))]
        entries.append((role if role in ROLES else 'other',values,counts))
        if not role:
            complete=False
    costs_by_period=[]
    for (unit,period),rows_ in sorted(costs.items()):
        parts=[observed_sum(col) for col in zip(*rows_)]
        costs_by_period.append(dict(unit=unit,period=period,total=as_text(observed_sum(parts)),
                                     **{k:as_text(v) for k,v in zip(spend,parts)}))
    totals={}
    if complete and entries:
        totals['work_basis']='ROLE_TOTALS' if aggregated else 'ACTIVITIES'
        roles=ROLES+('other',) if any(r[0]=='other' for r in entries) else ROLES
        totals['by_role']={role:as_text(observed_sum(observed_sum(row)
                    for name,row,_ in entries if role==name)) for role in roles}
        by_stage=[observed_sum(values[i] for _,values,_ in entries) for i in range(len(PHASES))]
        totals['by_stage']=dict(zip(PHASES,map(as_text,by_stage)))
        totals['person_minutes']=as_text(observed_sum(by_stage))
        totals['contacts']={}
        for i,field in enumerate(contacts):
            count=observed_sum(c[i] for _,_,c in entries)
            totals['contacts'][field]=int(count) if count is not None else None
    return totals,costs_by_period,missing_costs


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
        r=dict(method=k[0],group=len(results)+1,contacts=None,by_role=None,status='HOLD',
               reason='INCOMPLETE_OBSERVATIONS',person_minutes=None,
               timely_fraction=None,minutes_per_completion=None,cost_by_unit_period=None)
        results.append(r)
        harms=[number(o.get(f),count=True) for f in
               ('duplicate_effects','false_finality','other_critical_errors')]
        if any(harms):
            r.update(status='FAIL',reason='CRITICAL_OUTCOME')
        counts=[number(o.get(f),count=True) for f in ('assigned_work_items','attempted_work_items',
            'unattempted_items','eligible_items','attempted_eligible_items','unresolved_eligibility',
            'correct_timely_completions')]
        if not all(k):
            continue
        assigned,attempted,missed,eligible,tried,unknown,done=counts
        for a,b in [(attempted,assigned),(missed,assigned),(eligible,assigned),(tried,attempted),
                    (tried,eligible),(done,tried),(done,eligible),(done,attempted),(done,assigned)]:
            need(None in (a,b) or a<=b,'IMPOSSIBLE_DEMAND')
        need(None in (attempted,missed,assigned) or attempted+missed==assigned,'IMPOSSIBLE_DEMAND')
        need(None in (eligible,unknown,assigned) or eligible+unknown<=assigned,'IMPOSSIBLE_DEMAND')
        need(None in (eligible,tried,missed) or eligible-tried<=missed,'IMPOSSIBLE_DEMAND')
        r.update(assigned=assigned,attempted=attempted,unattempted=missed,eligible=eligible,
                 attempted_eligible=tried,unresolved=unknown,on_time=done,
                 dispatch_attempts=number(o.get('dispatch_attempts'),count=True))
        for field in ('assigned','attempted','unattempted','eligible','attempted_eligible',
                      'unresolved','on_time','dispatch_attempts'):
            if r[field] is not None:
                r[field]=int(r[field])
        r['elapsed_minutes']=as_text(number(o.get('elapsed_minutes')))
        r['known_eligible_fraction']=rate(done,eligible)
        if None not in counts and not unknown:
            r['timely_fraction']=r['known_eligible_fraction']
        effort,costs,missing=workload_items(groups[k])
        r.update(effort)
        time=number(r['person_minutes'])
        stated=number(o.get('total_person_minutes'))
        fixed=[number(o.get(f)) for f in
               ('fixed_person_minutes','variable_person_minutes','renewal_or_step_person_minutes')]
        known=[x for x in (time,stated,observed_sum(fixed)) if x is not None]
        need(len(set(known))<=1,'PERSON_TIME_DISAGREEMENT')
        need(not known or sum(x for x in fixed if x is not None)<=known[0],'PERSON_TIME_DISAGREEMENT')
        r['effort_minutes']=dict(zip(('fixed','variable','renewal_or_step'),map(as_text,fixed)))
        r['minutes_per_assignment']=rate(time,assigned)
        r['minutes_per_completion']=rate(time,done)
        for group in costs:
            for category in ('one_off_external_cost','recurring_external_cost'):
                group[category+'_per_completion']=rate(number(group[category]),done)
            group['per_completion']=rate(number(group['total']),done)
        r['cost_by_unit_period']=costs or None
        r['incomplete_cost_rows']=missing
        if (not any(harms) and time is not None and costs and not missing and
                None not in counts and not unknown):
            r['reason']='INDEPENDENT_DISPOSITION_REQUIRED'
    return results


def event_summary(data):
    """Optional local projections from an existing recorder. No identifiers in output."""
    import re
    def reference(v):
        need(type(v) is str and re.fullmatch(r'[A-Za-z0-9_.-]{1,64}',v),'BAD_REFERENCE')
        return v

    def natural(v):
        need(type(v) is int and v>=0,'BAD_DURATION')
        return v

    def shape(v, fields):
        need(type(v) is dict and set(v)==set(fields.split()),'EVENT_FIELDS')

    def ratio(n,d):
        return str(Decimal(n)/d) if n is not None and d else None

    projection=dict(authority=None,field_finding=None,status='UNVERIFIED')
    need(type(data) is dict,'EVENT_FORMAT')
    if data.get('schema')=='R318-visible-v1':
        shape(data,'schema observations')
        need(type(data['observations']) is list,'EVENT_FORMAT')
        visible=Counter()
        for sequence,e in enumerate(data['observations'],1):
            shape(e,'sequence language role section visible_ms')
            need(natural(e['sequence'])==sequence and e['language'] in ('en','fr','both')
                 and e['role'] in tuple(map(str,range(9))) and
                 re.fullmatch(r'guide|W(?:0[1-9]|1[0-9])|trial-T(?:0[1-9]|1[0-9]|20)',reference(e['section'])),
                 'UNKNOWN_VIEW')
            visible[('unassigned',*ROLES)[int(e['role'])]]+=natural(e['visible_ms'])
        return dict(projection,visible_ms_by_view=dict(visible),person_minutes=None,
                    scope='VISIBILITY_ONLY')
    shape(data,'schema method workload complete_roles events')
    per_attempt=data['schema']=='R318-service-v2'
    need((per_attempt or data['schema']=='R318-service-v1') and data['method'] in METHODS,'UNKNOWN_PROJECTOR')
    reference(data['workload'])
    roles=data['complete_roles']
    need(type(roles) is list and all(r in ROLES for r in roles) and len(set(roles))==len(roles)
         and type(data['events']) is list,'INCOMPLETE_FORMAT')
    schema={'assign':'item eligible','start':'item attempt assisted','outcome':'item attempt status proof',
            'work':'activity stage role seconds','effect':'item effect proof','contact':'contact category',
            'cost':'category amount charge unit period'}
    items={}
    attempts={}
    outcomes={}
    seen={}
    refs=set()
    by_role=Counter()
    by_phase=Counter()
    contacts=Counter()
    costs=defaultdict(Decimal)
    replayed=0
    for e in data['events']:
        need(type(e) is dict and type(e.get('kind')) is str and e['kind'] in schema,'UNKNOWN_EVENT')
        t=e['kind']
        shape(e,'id kind '+schema[t])
        eid=reference(e['id'])
        # JSON values 0 and false compare equal in Python, but must never coalesce.
        encoded=json.dumps(e,sort_keys=True,allow_nan=False)
        if eid in seen:
            need(encoded==seen[eid],'CONFLICTING_EVENT')
            replayed+=1
            continue
        seen[eid]=encoded
        if 'proof' in e:
            reference(e['proof'])
        if 'item' in e:
            item=reference(e['item'])
            if t=='assign':
                need(item not in items and e['eligible'] in ('yes','no','unknown'),'BAD_ASSIGNMENT')
                items[item]=dict(eligible=e['eligible'],first=None,finished=None,latest=None)
                continue
            need(item in items,'MISSING_ASSIGNMENT')
            state=items[item]
        if t=='start':
            key=reference(e['attempt'])
            need(type(e['assisted']) is bool and key not in attempts,'BAD_ATTEMPT')
            need(not per_attempt or state['finished'] is None,'ALREADY_COMPLETED')
            attempts[key]=(item,e['assisted'])
            state['latest']=key
            if state['first'] is None:
                state['first']=key
        elif t=='outcome':
            key=reference(e['attempt'])
            status=e['status']
            need(attempts.get(key,(None,))[0]==item and key not in outcomes and
                 (per_attempt or state['finished'] is None) and
                 status in ('pending','late','timely','abandoned','blocked','wrong','refused'),'BAD_OUTCOME')
            need(status not in ('timely','late') or state['eligible']=='yes','ELIGIBILITY_UNPROVED')
            # The original format permits one disposition per item. In a retry
            # export keep every outcome. Only one attempt can complete an item.
            outcomes[key]=status
            if not per_attempt or status in ('timely','late'):
                need(state['finished'] is None,'ALREADY_COMPLETED')
                state['finished']=key
        else:
            key={'contact':'contact','effect':'effect','cost':'charge','work':'activity'}[t]
            one=(key,reference(e[key]))
            need(one not in refs,'REPEATED_REFERENCE')
            refs.add(one)
            if t=='effect':
                need(state['first'] is not None,'NO_ATTEMPT')
            if t=='work':
                need(e['role'] in ROLES and e['stage'] in PHASES,'UNKNOWN_LABOUR')
                by_role[e['role']]+=natural(e['seconds'])
                by_phase[e['stage']]+=e['seconds']
            if t=='contact':
                need(e['category'] in CONTACTS,'UNKNOWN_CONTACT')
                contacts[e['category']]+=1
            if t=='cost':
                need(e['category'] in ('one_off','recurring'),'UNKNOWN_COST')
                amount=number(str(e['amount']))
                need(amount is not None,'MISSING_COST')
                costs[reference(e['unit']),reference(e['period']),e['category']]+=amount
    rows=list(items.values())
    # A concurrent failure cannot undo a completion, even if reported last.
    # Only an unfinished assignment follows its most recent start.
    for row in rows:
        row['result']=outcomes.get(row['finished'] or row['latest'])
    results=Counter(r['result'] for r in rows if r['result'])
    active=[r for r in rows if r['first']]
    eligible=sum(r['eligible']=='yes' for r in rows)
    started=sum(r['eligible']=='yes' for r in active)
    timely=results['timely']
    unassisted=sum(r['finished']==r['first'] and not attempts[r['first']][1]
                   for r in active if r['result']=='timely')
    total=sum(by_role.values()) if set(roles)==set(ROLES) else None
    if per_attempt:
        projection.update(attempt_outcomes=dict(Counter(outcomes.values())),
            first_attempt_outcomes=dict(Counter(outcomes.get(r['first'],'unreported') for r in active)),
            attempts_without_disposition=len(attempts)-len(outcomes))
    return dict(projection,method=data['method'],distinct_assignments=len(rows),attempted_items=len(active),
        replayed_events_ignored=replayed,attempts=len(attempts),unattempted=len(rows)-len(active),
        outcomes=dict(results),abandoned=results['abandoned'],starts_without_disposition=len(active)-sum(results.values()),
        eligible=eligible,attempted_eligible=started,unresolved_eligibility=sum(r['eligible']=='unknown' for r in rows),
        first_start_unassisted_timely=unassisted,correct_timely=timely,service=ratio(timely,eligible),
        success_among_eligible_starts=ratio(timely,started),distinct_effect_refs=sum(k=='effect' for k,v in refs),
        seconds_by_role={r:by_role[r] if r in roles else None for r in ROLES},reported_stage_seconds=dict(by_phase),
        reported_contacts=dict(contacts),person_minutes=ratio(total,60),minutes_per_assignment=ratio(total,60*len(rows)),
        minutes_per_correct_timely=ratio(total,60*timely),
        reported_costs=[dict(unit=u,period=p,category=c,amount=str(a)) for (u,p,c),a in sorted(costs.items())])


def unique_fields(pairs):
    need(len(dict(pairs))==len(pairs),'REPEATED_FIELD')
    return dict(pairs)


def main(folder):
    work,out=rows(folder/'Workload-comparison.csv'),rows(folder/'Workload-outcomes.csv')
    current=bool(out and 'assigned_work_items' in out[0])
    return dict(scope='redacted aggregate only',authority=None,
        workload=compare(work,out) if current else measure(work,out),
        journeys=observe(rows(folder/'Observation-record.csv')))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('source',type=Path)
    ap.add_argument('--events',action='store_true',help='Read one redacted local service or view export')
    options=ap.parse_args()
    try:
        summary=(event_summary(json.loads(options.source.read_bytes(),object_pairs_hook=unique_fields))
                 if options.events else main(options.source))
    except (ValueError,OSError,InvalidOperation):
        ap.error('Invalid local record. Verify source, event order, fields, references and amounts.')
    print(json.dumps(summary,indent=2))
