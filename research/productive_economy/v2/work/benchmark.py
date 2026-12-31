"""Executable comparisons. No ledger writes. Published CPU times are observations, never replay targets."""
from pathlib import Path
import argparse,hashlib,json,zlib,lzma,bz2,itertools,subprocess,resource,time,sys,struct
import range as tool
import check
D=Path(__file__).resolve().parent
def require(expr):
    if not expr:raise ValueError('control failed')
def clock():
    c=resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time_ns()+round((c.ru_utime+c.ru_stime)*1e9)
def timed(fn,*args):
    start=clock()
    v=fn(*args)
    return v,clock()-start
def zstd(data,dec=False):
    return subprocess.run(['zstd','-q','-T1','-d' if dec else '-19','-c'],input=data,capture_output=True,check=True).stdout
codecs={'zlib9':(lambda b:zlib.compress(b,9),zlib.decompress),
        'bz2':(bz2.compress,bz2.decompress),'xz6':(lambda b:lzma.compress(b,preset=6),lzma.decompress),
        'zstd19':(zstd,lambda b:zstd(b,True))}
def measure(batch):
    f=check.load(batch)
    files=list(f.values())
    packet,make=timed(tool.build,batch)
    audit,verify=timed(check.check,batch,packet)
    raw=tool.encode(files,compress=False,trim=False)
    short=tool.encode(files,compress=False)
    fixed=tool.encode(files,trim=False)
    a,b=struct.unpack('>II',packet[:8])
    require(a+b+8==len(packet) and len(packet)<=len(fixed))
    concat=b''.join(files)
    out=dict(source_bytes=len(concat),single_xor=max(map(len,files)),raw_pq=len(raw),raw_unequal=len(short),
             zlib_pq_equal=len(fixed),qualified_pq=len(packet),widths=[a,b],sha256=hashlib.sha256(packet).hexdigest(),
             audit=audit,backup={},fixed_pq_payloads={},traffic={},cpu_ns=dict(build=make,acceptance=verify))
    variants={}
    for key,(enc,dec) in codecs.items():
        r,cpu=timed(enc,concat)
        rec,dec_cpu=timed(dec,r)
        require(rec==concat)
        out['backup'][key]=len(r)
        out['cpu_ns'][key+'_backup']=cpu
        out['cpu_ns'][key+'_restore']=dec_cpu
        rows=[enc(x) for x in files]
        require(all(dec(y)==x for x,y in zip(files,rows)))
        variants[key]=rows
        # Equal-row byte comparator. Its decoder has no new acceptance under the order.
        w=max(map(len,rows)); p,q=tool.fold(enumerate(rows,1))
        full=struct.pack('>II',w,w)+p.to_bytes(w,'little')+q.to_bytes(w,'little')
        out['fixed_pq_payloads'][key]=len(full)
    out['best_backup']=min(out['backup'].values())
    out['best_fixed_pq_payload']=min(out['fixed_pq_payloads'].values())
    out['best_fixed_pq_method']=min(out['fixed_pq_payloads'],key=out['fixed_pq_payloads'].get)
    out['minimum_direct_pair_bytes']=sum(sorted(map(len,files))[:2])
    costs=[]
    for i,j in itertools.combinations(range(len(files)),2):
        costs.append(min(len(files[i])+len(files[j]),*(len(x[i])+len(x[j]) for x in variants.values())))
    out['traffic']=dict(pair_requests=len(costs),online_pairs_strictly_cheaper=sum(x<len(packet) for x in costs),
        online_pairs_equal=sum(x==len(packet) for x in costs),best_online=min(costs),worst_online=max(costs))
    out['cpu_ns']['repair_largest_pair']=timed(tool.recover,batch,packet,{n:f[n] for n in sorted(f,key=lambda n:-len(f[n]))[2:]})[1]
    return out
def report():
    rows={}
    for k in 'ABC':
        rows[k]=measure(k)
        print(k,json.dumps(rows[k]),file=sys.stderr,flush=True)
    ans={'terms':tool.PIN,'batches':rows,'zstd':subprocess.check_output(['zstd','--version'],text=True).strip(),
        'scope':'A known batch. B and C disjoint held-out source inventories. No benchmark launches a payment. Timings vary.'}
    for title,batches in [('all','ABC'),('fresh','BC')]:
        ans[title]={k:sum(rows[b][k] for b in batches) for k in ('source_bytes','single_xor','raw_pq','raw_unequal','zlib_pq_equal','qualified_pq','best_backup','best_fixed_pq_payload')}
        ans[title]['cpu_ns']={k:sum(rows[b]['cpu_ns'][k] for b in batches) for k in rows['A']['cpu_ns']}
        ans[title]['online_pairs_strictly_cheaper']=sum(rows[b]['traffic']['online_pairs_strictly_cheaper'] for b in batches)
    return ans
if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--verify',action='store_true')
    a=arg.parse_args()
    obs=report()
    if a.verify:
        def deterministic(x):
            if type(x)!=dict:return x
            return {k:deterministic(v) for k,v in x.items() if k!='cpu_ns'}
        require(deterministic(obs)==deterministic(json.loads((D/'results.json').read_bytes())))
        print('PASS')
    else:print(json.dumps(obs,indent=2,sort_keys=True))
