"""Historical timing readback of two public W3 L1 archives. No network or node."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from clocks import summarize

PINS = {'l1b':'4ba42889f398bcd1cc2b5a1d704e0701a2581cd6e1e7560260f0b33f133bee5e',
        'l1c':'fe3fd2d77dce15270eecbab70ddab9dc19e80b5f86eabe7eef54ab9f276b8691'}


def audit(path, pin):
    with path.open('rb') as stream:
        if sha256(stream.read()).hexdigest()!=pin:
            raise ValueError('wrong archive digest')
        with ZipFile(stream) as z:
            rows=json.loads(z.read('public/eth.json'))['runs'][0]['rows']
            cps=json.loads(z.read('public/checkpoints.json'))
    checkpoints={r['checkpoint']['height']:r for r in cps}
    if len(checkpoints)!=len(cps) or len(cps)!=16 or len(rows)!=497:
        raise ValueError('incomplete history')
    points=[]
    ids,txs=set(),set()
    for row in rows:
        cp=checkpoints[row['checkpoint_height']]
        due,sent,inc,final=(row[k+'_ns'] for k in ('due','sent','included','final'))
        kind={'warmup':'warmup','local':'payment','hot':'payment','refund':'refund','paid':'job'}[row['kind']]
        count={'job':5,'refund':2}.get(kind,1)
        if not (row['id'] not in ids and count==len(row['times'])==len(row['heights'])==len(row['txs'])
                and row['times'][0][0]==sent and row['times'][-1][-1]==inc
                and max(row['heights'])<=row['checkpoint_height']
                and due<=sent<=inc<=cp['observed_ns']<=cp['verified_ns']==final):
            raise ValueError('unbound terminal clock')
        ids.add(row['id'])
        txs.update(row['txs'])
        if kind!='warmup':
            points.append((kind,due,sent,inc,final))
    result=summarize(points)
    if len(txs)!=668 or {k:v['n'] for k,v in result.items()}!={'payment':448,'job':42,'refund':3}:
        raise ValueError('wrong workload')
    return result


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('w3_clocks.py L1B_ARCHIVE L1C_ARCHIVE')
    print(json.dumps({k:audit(Path(path),PINS[k]) for k,path in zip(PINS,sys.argv[1:],strict=True)},
                     sort_keys=True,indent=2))
