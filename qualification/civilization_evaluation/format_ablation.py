"""Use identical authorized orders and packs to measure ordinary literal, Zstandard and hierarchical delta representations."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from .catalogs import create_case
from .common import data, save
from .conventional import solve
from .exact import optimum
from .meter import fetch
from .portable_sources import open_projection


def compare(packet, stage='FC-I'):
    sources=open_projection(packet/'corpus');doc=data(packet/'stages'/stage/'technical-report.json');results=[]
    with TemporaryDirectory() as tmp:
        for i,o in enumerate(doc['results']):
            root=Path(tmp)/str(i);case,_=create_case(sources,stage,i,bytes.fromhex(doc['stage_reveal_hex']),root);models={}
            for label,kinds in [('raw',['raw']),('whole_object_zstd',['zstd']),('base_relative_zstd',['zstd-dict']),('all_formats',['raw','zstd','zstd-dict'])]:
                restricted=deepcopy(case)
                for provider in restricted['offers']:
                    provider['available']=provider['available'] and all(m['codec'] in kinds for m in provider['members'])
                bound=optimum(restricted);plan=solve(restricted)
                if bound is None:
                    if plan['status']!='infeasible':raise ValueError('infeasibility disagrees')
                    models[label]={'status':'infeasible','minimum_billed_bytes':None}
                else:
                    measured=fetch(case,plan,root,Path(tmp)/'verified',bound)
                    if measured['billed_bytes']!=bound:raise ValueError('competing specialist exactness differs')
                    models[label]={'status':'delivered','minimum_billed_bytes':bound,'body_bytes':measured['body_bytes'],'requests':measured['requests'],'output_bytes':measured['output_bytes']}
            results.append({'case_id':o['case_id'],'original_budget':case['budget_bytes'],'representations':models})
    return {'schema':'sovereign.civilization.same-input-format-ablation.v1','stage':stage,'endpoint_semantics':'same exact independently authenticated holdings, outputs, source availability and globally fixed budget; each group only restricts available representation families. Positive choices physically exercised.','rows':results,'summary':{name:{'orders_fulfilled':sum(q['representations'][name]['status']=='delivered' for q in results),'feasible_wire_sum':sum(q['representations'][name]['minimum_billed_bytes'] or 0 for q in results)} for name in models},'scope':'Finite per-offer comparison, no universal maximum or inference that the R01 engine invented Zstandard or generally surpasses a deployed backup system.'}


if __name__=='__main__':
    from argparse import ArgumentParser
    p=ArgumentParser();p.add_argument('--packet',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();save(a.output,compare(a.packet))
