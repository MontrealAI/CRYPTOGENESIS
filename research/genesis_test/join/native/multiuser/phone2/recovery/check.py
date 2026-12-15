"""Compare cold browser replay to the exact signer-free native port, including negatives."""
import json,sys
from pathlib import Path
import port
path=Path(sys.argv[1])
d=json.loads((path/'certified.json').read_bytes())
view=json.loads((path/'replay.json').read_bytes())
def need(v):
    if not v:
        raise ValueError('recovery mismatch')
reference=port.replay(d['history'],True)
need(view==reference and all(v[0] for v in view["refusals"].values()))
need(d['noDuplicate'] and d['restoredSameKey'] and d["balances"]==[100,84,70])
rows=reference['rows']
need(len(rows)==4 and all(len(r["certificate"])>=3 for r in rows))
who=d['history']['seals'][1]['native_block']['body']['transactions'][0]['body']['payload']['account']
need([r['accounts'][who] for r in rows[1:]]==[[100,0],[84,1],[70,2]])
need([r['fees'] for r in rows]==[9,14,9,9])
need([r['ids'][0] for r in rows[2:]]==d["ids"])
need(rows[2]['settlements'][0]==d['priorSettlement'])
need(d["pin"]["chain"]==reference["chain"] and d["pin"]["tip"]==rows[0]['receipt']['block_hash'])
print(json.dumps(dict(chain=reference['chain'],tip=reference["tip"],anchors=d['pin'],source='browser-recovery-local',
                      payments=d['ids'],settlement=d['priorSettlement'],balances=d['balances'],
                      columns=['balance','nonce'],observed=[r['accounts'][who] for r in rows[1:]],
                      matching_blocks=len(rows),matching_refusals=sorted(reference['refusals'])),indent=2))
