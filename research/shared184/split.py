"""U4 adapter. The child signs, the replay path only uses public evidence."""
from pathlib import Path
import sys
from common import c,check,ledger,placement,pin,loads,workload,LIB
from study import TOPOLOGY


def binding(cfg,cell,launch):
    method=cell['method']
    nodes,workers=TOPOLOGY[method]
    roles=sorted(launch['policies'])
    signer_pids=[s[0] for s in launch['signers']]
    node_pids=[s[1] for s in launch['initial']]
    # Enforce constant residency for every signer and non-terminated node.
    # Bind replacements to the original tip and to subsequent signatures in replay.
    monitored=node_pids[:{'loss':4,'fault':3}.get(method,nodes)]
    check(launch['placement']==placement(25,nodes,workers) and launch['repeat']==cell['repeat']
          and launch['kind']==cell['kind'] and launch['trace']==cell['schedule']
          and launch['window']==cell['interval_s'],'wrong trace or placement')
    return dict(config=pin(cfg),cell=cell,chain=dict(id=launch['initial'][0][3],genesis=pin(launch['genesis'])),
                members=[pin(launch['policies'][r]) for r in roles],pids=monitored+signer_pids,
                initial_nodes=node_pids,layout=cfg['layouts'][method],active_observed=None)


def timeline(root,cell):
    rows,_=workload(cell['kind'],cell['repeat'])
    times=c.read(root/'finish.json')['timings']
    txs={}
    with (root/'blocks.jsonl').open('rb') as tape:
        for h,line in enumerate(tape,1):
            tx,=loads(line)['body']['transactions']
            txs[h]=pin(tx)
    for r,t in zip(rows,times,strict=True):
        r.update(sent_ns=t[0][1],included_ns=t[-1][4],verified_ns=t[-1][5],final_ns=t[-1][2],heights=[x[0] for x in t],steps_ns=[x[2] for x in t],
                 offchain_ns=sum(x[3] for x in t),txs=[txs[x[0]] for x in t])
    return rows


def run(work,out,cfg,cell,library,phase):
    from run import execute
    check(library.resolve()==LIB,'provider drift')
    p=placement(25,*TOPOLOGY[cell['method']])
    def notify(label):
        if label=='idle':
            c.write(out/'binding.json',binding(cfg,cell,c.read(work/'public/launch.json')))
        phase(label)
    limits=cfg['limits']
    execute(work,p,cell['kind'],cell['repeat'],limits['min_available_outside_budget'],limits['stop_free'],notify)
    for name in ('launch.json','blocks.jsonl','finish.json'):
        (work/'public'/name).rename(out/name)
    c.write(out/'rows.json',timeline(out,cell))


def replay(out,cfg,cell):
    import shared_replay
    launch=c.read(out/'launch.json')
    check(c.read(out/'binding.json')==binding(cfg,cell,launch),'initial binding')
    result=shared_replay.replay(out,embedded=True)
    rows=timeline(out,cell)
    check(rows==c.read(out/'rows.json') and result['active']==25 and
          result['height']==sum(len(x['heights']) for x in rows),'changed rows')
    return dict(active=25,tip=result['tip'],height=result['height'],quorum=17,rows=rows,terminal_escrow=0,
                duties=dict(performed=result['performed'],included=result['included']),
                settlements=result['settlements'],outage=result['outage'],local_ipc=result['metrics']['ipc_payload'],simultaneous_seats=25)
