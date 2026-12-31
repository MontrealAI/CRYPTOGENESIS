"""Reprice data retention mechanically at fixed demand. No second economic path is implied."""
from pathlib import Path
import csv,json,zipfile,base64
root=Path(__file__).resolve().parent
with zipfile.ZipFile(root/'proof.zip') as z:
    p=json.loads(z.read('4'))
    sig=p['block']['body']['transactions'][0]['signatures']
    size=sum(len(base64.b64decode(x,validate=True)) for x in sig.values())
    if size!=20397:raise ValueError('unexpected native signature length')
rows=[]
with (root.parent/'data/fast.csv').open(newline='') as stream:
    for r in csv.DictReader(stream):
        i=int(r['instructions']);b=int(r['blocks']);stored=int(r['stored'])
        # Current encoded certificate cost remains in stored. Add only omitted per-instruction
        # dual signatures and two witness signatures for each projected block, as raw binary.
        extra=size*(i+2*b)
        lanes=int(r['lanes']);required=(stored+extra+8999999999)//9000000000
        rows.append(dict(t=int(r['t']),date=r['date'],instructions=i,blocks=b,
            compact=stored,additional_pair_bytes=extra,total_with_pairs=stored+extra,
            lanes=lanes,retention_lanes_needed=required,lanes_missing=max(0,required-lanes)))
out=dict(scope='Static sensitivity at the same modeled work, no economic rerun. Single-copy archival bytes, no replication.',
         signature_pair_raw_bytes=size,months_exceeding=sum(r['lanes_missing']>0 for r in rows),
         first_exceedance=next((r['date'] for r in rows if r['lanes_missing']),None),
         compact_bytes=sum(r['compact'] for r in rows),with_pairs_bytes=sum(r['total_with_pairs'] for r in rows),
         largest_deficit=max(rows,key=lambda r:r['lanes_missing']) if any(r['lanes_missing'] for r in rows) else None,terminal=rows[-1])
print(json.dumps(out,indent=2))
