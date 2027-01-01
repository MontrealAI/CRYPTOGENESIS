"""Prospective E trial. The selected service is fixed by next-terms.json."""
from pathlib import Path
import itertools,json,struct,hashlib,zlib,bz2,subprocess,sys
from alternative import pack,decode,need
import extension,benchmark
from benchmark import clock,timed
import range as base
def run():
    f=extension.files()
    packet,build=timed(pack,f.values())
    widths=struct.unpack('>II',packet[:8])
    print('E bytes',len(packet),file=sys.stderr,flush=True)
    start=clock()
    def fail(p,files):
        try:decode('E',p,files)
        except ValueError:return
        raise ValueError('false acceptance')
    need(decode('E',packet,f)==f)
    for name in f:
        need(decode('E',packet,{n:v for n,v in f.items() if n!=name})==f)
    pairs=triples=0
    for i,j in itertools.combinations(f,2):
        pair={k:v for k,v in f.items() if k not in [i,j]}
        need(decode('E',packet,pair)==f)
        need(decode('E',packet,{**pair,i:f[i][:-1]})==f)
        need(decode('E',packet,{**pair,i:bytes(len(f[i])),j:bytes(len(f[j]))})==f)
        pairs+=1
    for lost in itertools.combinations(f,3):
        fail(packet,{k:v for k,v in f.items() if k not in lost})
        triples+=1
    fail(packet,{**f,'extra':b''})
    fail(packet[:-1],f)
    fail(packet[:-1]+bytes([packet[-1]^1]),f)
    test=clock()-start
    logs={}
    joined=b''.join(f.values())
    for codec,(enc,dec) in benchmark.codecs.items():
        start=clock()
        full=enc(joined)
        need(joined==dec(full))
        compressed=[enc(b) for b in f.values()]
        need(all(dec(y)==x for x,y in zip(f.values(),compressed)))
        trimmed=base.encode(compressed,compress=False)
        equal=base.encode(compressed,compress=False,trim=False)
        if codec=='bz2':need(trimmed==packet)
        if codec=='zlib9':need(benchmark.check.oracle(f)==trimmed)
        lengths=sorted(map(len,compressed),reverse=True)
        need(sum(lengths[:2])+8==len(trimmed))
        logs[codec]=dict(backup_bytes=len(full),trimmed=len(trimmed),equal=len(equal),max_direct_pair=sum(lengths[:2]),comparison_cpu_ns=clock()-start)
    return dict(selected='bz2',files=len(f),source_bytes=len(joined),terms=extension.PIN,
                packet_sha256=hashlib.sha256(packet).hexdigest(),bytes=len(packet),widths=widths,
                production_cpu_ns=build,test_cpu_ns=test,byte_controls=logs,delta_vs_zlib=logs['zlib9']['trimmed']-len(packet),
                byte_regret=len(packet)-min(x['trimmed'] for x in logs.values()),single=len(f),pairs=pairs,
                mixed=pairs,corrupt=pairs,triple_refusals=triples,other_refusals=3,status='PASS',
                scope='Disjoint E. Byte controls, decompression checks and complete fault suite on selected method. No native job or proceeds.')
if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))
