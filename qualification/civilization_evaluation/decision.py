"""Registered finite paired analysis; preserve missing prices, losing cases and all ties."""
from fractions import Fraction
from math import comb
from statistics import median


def seconds_ns(trial):
    return trial['elapsed_ns'] + (trial['wire_bytes']*1_000_000_000+524288)//1048576 + trial['requests']*25_000_000


def summarize(cases, trials, ledgers, services):
    arms=sorted(ledgers);positive=[i for i,case in enumerate(cases) if case['minimum_wire'] is not None];stats={}
    for name in arms:
        roster=ledgers[name]; stage=trials[name]; records=[]
        for j,case in enumerate(cases):
            items=stage[j]; correct=len(items)==7 and all(x['qualified'] for x in items)
            economic_quality=correct and all(x['wire_bytes']==(case['minimum_wire'] or 0) for x in items)
            sample=[seconds_ns(x) for x in items if x['qualified']]; records.append({'case_id':case['id'],'physical_correct':correct,'optimal_wire':economic_quality,'qualified_repeats':len(sample),'reference_ns':int(median(sample)) if len(sample)==7 else None})
        body=all(row['physical_correct'] for row in records);quality=body and all(row['optimal_wire'] for row in records)
        accounted=roster.get('complete_cost_eligible') is True and not roster.get('unmeasured_material_inputs') and type(roster.get('attributed_setup_ns')) is int and roster['attributed_setup_ns']>=0
        setup=roster.get('attributed_setup_ns',0) or 0
        warm=int(median(services)) if name=='R' and services else 0
        operating=sum(row['reference_ns'] for row in records if row['reference_ns'] is not None)+warm
        setup+=roster.get('shared_source_setup_ns',0);stats[name]={'physical_pass':body,'all_exact_wire':quality,'complete_cost_measured':accounted,'attributed_setup_ns':setup,'warm_service_boot_ns':warm,'measured_deployment_operating_ns':operating,'observed_total_ns':operating+setup,'complete_cost_per_accepted_ns':(operating+setup+len(positive)//2)//len(positive) if accounted and body else None,'unmeasured_material_inputs':roster.get('unmeasured_material_inputs',[]),'cases':records}
    def pair(faster,other):
        if faster not in stats or other not in stats:return {'eligible':False,'reason':'arm absent'}
        a,b=stats[faster],stats[other];comparable=all(x['physical_pass'] and x['all_exact_wire'] for x in (a,b));wins=sum((a['cases'][j]['reference_ns'] or 0)<(b['cases'][j]['reference_ns'] or 0) for j in positive) if comparable else None
        complete=comparable and a['complete_cost_measured'] and b['complete_cost_measured'];p=Fraction(sum(comb(len(positive),k) for k in range(wins,len(positive)+1)),2**len(positive)) if comparable else None
        return {'equal_complete_wire_quality':comparable,'matched_complete_resources':bool(complete),'strictly_faster_pairs':wins,'positive_pairs':len(positive),'exact_sign_tail_numerator':p.numerator if p is not None else None,'exact_sign_tail_denominator':p.denominator if p is not None else None,'observed_operating_total_no_setup_at_least_10pc_lower':a['measured_deployment_operating_ns']*10<=9*b['measured_deployment_operating_ns'] if comparable else None,'complete_at_least_10pc_lower':a['observed_total_ns']*10<=9*b['observed_total_ns'] if complete else None,'threshold_met':bool(complete and wins>=14 and a['observed_total_ns']*10<=9*b['observed_total_ns'])}
    causal=pair('D','C');rivals={a:pair('D',a) for a in ('A','B','R')}
    # A fully observed but less capable comparator cannot veto a better candidate. It remains reported.
    qualified=[a for a in ('A','B','R') if a in stats and stats[a]['physical_pass'] and stats[a]['all_exact_wire']]
    all_present=all(a in stats for a in ('A','B','C','D','R'))
    all_known=all_present and bool(causal.get('matched_complete_resources')) and bool(qualified) and all(stats[a]['complete_cost_measured'] for a in qualified)
    strong=min(qualified,key=lambda a:stats[a]['observed_total_ns']) if all_known else None
    competitive=stats['D']['observed_total_ns']<=stats[strong]['observed_total_ns'] if strong else None
    if 'D' in stats and not stats['D']['physical_pass']:verdict='NO-GO';cause='An inherited physical delivery/classification failed.'
    elif 'D' in stats and not stats['D']['all_exact_wire']:verdict='NO-GO';cause='The inherited arm exceeded a registered finite optimum.'
    elif not all_known:verdict='INCONCLUSIVE';cause='One or more required matched comparator or material-cost measurements are unavailable.'
    elif not causal['threshold_met'] or not competitive:verdict='NO-GO';cause='The fixed matched-C threshold or alternative competitive test was not met.'
    else:verdict='GO';cause='The registered matched-C improvement and strong alternatives competitive gate were jointly met.'
    improved=pair('E','D');strong_gain=rivals.get(strong) if strong else None
    optional=[]
    for label,r in [('strong_alternative',strong_gain),('improved_constructor',improved)]:
        if r and r.get('matched_complete_resources') and r.get('threshold_met'):
            optional.append((Fraction(r['exact_sign_tail_numerator'],r['exact_sign_tail_denominator']),label))
    accepted=[]
    for ix,(p,label) in enumerate(sorted(optional)):
        if p>Fraction(1,20*(2-ix)):break
        accepted.append(label)
    return {'decision':verdict,'reason':cause,'primary_causal_C_vs_D':causal,'separate_alternatives':rivals,'cheapest_eligible_alternative':strong,'qualifying_alternative_ids':qualified,'no_more_expensive_than_alternative':competitive,'separate_procedure_E_vs_D':improved,'secondary_holm_accepted':accepted,'arms':stats,'test_cases':len(cases),'positive_cases':len(positive),'scope':'Authenticated same-task valueless recovery under one administration. Projected link, observed local execution. Retained costs and missing material inputs remain explicit.'}
