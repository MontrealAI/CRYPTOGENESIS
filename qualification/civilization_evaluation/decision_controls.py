"""Pre-open synthetic outcome tests for the frozen paired rule, including incomplete and adverse cases."""
from copy import deepcopy
from .common import require
from .decision import summarize


def controls():
    cases=[{'id':str(i),'minimum_wire':128 if i<18 else None} for i in range(24)]
    elapsed={'A':1800000000,'B':1400000000,'C':2000000000,'D':1000000000,'E':700000000,'R':1300000000}
    ledger={a:{'complete_cost_eligible':True,'attributed_setup_ns':1000,'unmeasured_material_inputs':[]} for a in elapsed}
    ts={a:[[{ 'qualified':True,'wire_bytes':c['minimum_wire'] or 0,'requests':int(c['minimum_wire'] is not None),'elapsed_ns':v} for _ in range(7)] for c in cases] for a,v in elapsed.items()}
    out={}
    def check(label,outcome,measure=ts,cost=ledger):
        r=summarize(cases,measure,cost,[123]);require(r['decision']==outcome,label+' unexpected '+r['decision']);out[label]={'decision':r['decision'],'pair_wins':r['primary_causal_C_vs_D'].get('strictly_faster_pairs'),'alternative':r['cheapest_eligible_alternative'],'accepted_secondaries':r['secondary_holm_accepted']};return r
    check('known_dominating_measured_method','GO')
    tie=deepcopy(ts);tie['D']=deepcopy(tie['C']);check('matched_ties_no_reward','NO-GO',tie)
    undocumented=deepcopy(ledger);undocumented['D']['unmeasured_material_inputs']=['unmetered unmatched constructor operating input'];check('unmeasured_material_inputs','INCONCLUSIVE',cost=undocumented)
    poorer=deepcopy(ts);poorer['D'][0][0]['wire_bytes']+=1;check('higher_transferred_bytes','NO-GO',poorer)
    weak=deepcopy(ts);weak['B'][1][0]['qualified']=False;r=check('observed_lower_quality_alternative_does_not_override_strong_measured_ones','GO',weak);require(set(r['qualifying_alternative_ids'])=={'A','R'},'failed comparator missing from record or incorrectly remains economically eligible')
    many=deepcopy(ts)
    for j in range(5):many['D'][j]=deepcopy(many['C'][j])
    check('thirteen_strict_wins_fails_fixed_count','NO-GO',many)
    return {'schema':'sovereign.civilization.paired-rule-controls.v1','data':'synthetic only, no protected case opened, no payable authority','controls':out}

if __name__=='__main__':
    import json
    print(json.dumps(controls(),sort_keys=True,indent=2))
