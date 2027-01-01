"""Read-only, after native certification. Directory indices are locators only."""
import hashlib,json,sys,zipfile,tempfile,statistics,time,bisect
from pathlib import Path
D=Path(__file__).parent
def sha(x):return hashlib.sha256(x).hexdigest()
def run(src,second):
 assert sha(src.read_bytes())=='3cacd4b109f3a1a2a267f120a468a57351bf71d888134e6bd071a812412530b7'
 with tempfile.TemporaryDirectory() as td,zipfile.ZipFile(src) as f:
    parent=Path(td)
    names=[s for s in f.namelist() if s.startswith('work/proof2/order/chain/seals/') and s.endswith('.json')]
    assert len(names)==12
    for i in names:
        p=parent/Path(i).name
        assert not p.exists()
        p.write_bytes(f.read(i))
    return [trial(parent,36),trial(second/'return/seals',4)]
def trial(root,count):
 start=time.process_time_ns()
 rows=[];bs=0;hs=[]
 for p in sorted(root.glob('*.json')):
    b=p.read_bytes();bs+=len(b);hs.append(sha(b))
    block=json.loads(b)['native_block']['body']
    for i,e in enumerate(block['transactions']):
        tid=sha(json.dumps(e,separators=(',',':'),sort_keys=True).encode())
        rows.append((tid,(block['height'],i)))
 d=dict(rows)
 assert len(rows)==len(d)==count
 if count==4:assert list(d)==json.loads((D/'client.json').read_bytes())['ids']
 build=time.process_time_ns()-start
 queries=list(d)+['0'*64,'f'*64]
 def seq(k):return next((v for t,v in rows if t==k),None)
 arrays=sorted(rows)
 def binary(k):
    i=bisect.bisect_left(arrays,(k,))
    return arrays[i][1] if i<len(arrays) and arrays[i][0]==k else None
 def measure(fn):
    for k in queries:assert seq(k)==fn(k)
    q=[]
    for _ in range(11):
        t=time.process_time_ns()
        for i in range(1000):
            for k in queries:fn(k)
        q.append(round((time.process_time_ns()-t)/(1000*len(queries)),2))
    return [min(q),statistics.median(q),max(q)]
 return dict(seals=len(hs),bytes=bs,records=len(d),misses=2,manifest=hs,positions=d,build_ms=build/1e6,
             compact_bytes=len(json.dumps(d,separators=(',',':'))),ns_query={k:measure(fn) for k,fn in [('scan',seq),('sorted',binary),('ordinary',d.get)]})
if __name__=='__main__':
 assert __debug__
 print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1))
