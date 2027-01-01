"""Retrospective compressed parity comparison for B and C. Outside the signed native trial."""
from pathlib import Path
import argparse,bz2,hashlib,itertools,json,struct,time
import range as original
import check, extension
D=Path(__file__).resolve().parent
def need(b):
    if not b:raise ValueError('alternate packet refused')
def pack(files,pad=False):
    return original.encode([bz2.compress(b,9) for b in files],compress=False,trim=not pad)
def decode(batch,pkt,files):
    meta=extension.inventory() if batch=="E" else original.spec(batch)
    need(set(files)<=set(meta) and len(pkt)>=8)
    a,b=struct.unpack('>II',pkt[:8])
    need(len(pkt)==8+a+b and 0<b<=a<=max(m['bytes'] for m in meta.values())+1024)
    good={k:files[k] for k,m in meta.items() if k in files and original.valid(m,files[k])}
    keys={j:n for j,n in enumerate(meta,1)}
    missing=[j for j,n in keys.items() if n not in good]
    need(len(missing)<=2)
    x,y=original.fold((j,bz2.compress(good[n],9)) for j,n in keys.items() if n in good)
    p=original.integer(pkt[8:8+a])^x
    need(p.bit_length()<=8*a)
    def uncompress(k,bits):
        stream=bz2.BZ2Decompressor()
        try:out=stream.decompress(bits.to_bytes(a,'little'),max_length=meta[k]['bytes']+1)
        except (OSError,EOFError) as e:raise ValueError('bad compressed source') from e
        need(stream.eof and not any(stream.unused_data) and original.valid(meta[k],out))
        return out
    if len(missing)==2:
        i,j=missing
        m=(1<<(8*b))-1
        q=original.integer(pkt[8+a:])^(y&m)
        left=original.scale(q^original.scale(p&m,j,b),original.row(i^j).index(1),b)
        right=(p&m)^left
        for u,v in ((left|(p&~m),right),(left,right|(p&~m))):
            try:pair={keys[k]:uncompress(keys[k],val) for k,val in ((i,u),(j,v))}
            except ValueError:continue
            good.update(pair)
            break
        else:raise ValueError('bad pair')
    elif missing:
        k=keys[missing[0]]
        good[k]=uncompress(k,p)
    restored={n:good[n] for n in meta}
    need(pkt==pack(restored.values()))
    return restored
def study(batch):
    f=check.load(batch)
    t=time.process_time_ns()
    pkt=pack(f.values())
    production=time.process_time_ns()-t
    t=time.process_time_ns()
    n=0
    need(decode(batch,pkt,f)==f)
    for k in f:need(decode(batch,pkt,{i:v for i,v in f.items() if i!=k})==f)
    for i,j in itertools.combinations(f,2):
        left={k:v for k,v in f.items() if k not in [i,j]}
        need(decode(batch,pkt,left)==f)
        need(decode(batch,pkt,{**left,i:f[i][:-1]})==f)
        need(decode(batch,pkt,{**left,i:bytes(len(f[i])),j:bytes(len(f[j]))})==f)
        n+=1
    def refusal(pkt,test):
        try:decode(batch,pkt,test)
        except ValueError:return
        raise ValueError('false acceptance')
    r=0
    for lost in itertools.combinations(f,3):
        refusal(pkt,{k:v for k,v in f.items() if k not in lost})
        r+=1
    refusal(pkt,{**f,'extra':b''})
    refusal(pkt[:-1],f)
    refusal(pkt[:-1]+bytes([pkt[-1]^1]),f)
    qa=time.process_time_ns()-t
    native=original.build(batch)
    baseline=json.loads((D/'results.json').read_bytes())['batches'][batch]
    need(hashlib.sha256(native).hexdigest()==baseline['sha256'])
    need(len(pack(f.values(),True))==baseline['fixed_pq_payloads']['bz2'])
    return dict(status='PASS',bytes=len(pkt),sha256=hashlib.sha256(pkt).hexdigest(),
                packets={'zlib_equal':baseline['zlib_pq_equal'],'zlib_trim':len(native),'bz2_equal':baseline['fixed_pq_payloads']['bz2'],'bz2_trim':len(pkt)},
                singles=len(f),pairs=n,mixed=n,corrupt=n,triple_refusals=r,other_refusals=3,production_ns=production,test_ns=qa)
def compare():
    batches={k:study(k) for k in 'BC'}
    total={key:sum(b['packets'][key] for b in batches.values()) for key in batches['B']['packets']}
    return dict(scope='Post-hoc challenger on B and C only. Same frozen public bytes and fault cases. Technical test only. No new purchase or signed native acceptance.',batches=batches,total=total)
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=['compare','emit','restore'])
    cli.add_argument('batch',nargs='?',choices=["B","C","E"])
    cli.add_argument('--input',type=Path)
    cli.add_argument('--packet',type=Path)
    cli.add_argument('--output',type=Path)
    args=cli.parse_args()
    if args.action=='compare':print(json.dumps(compare(),indent=2,sort_keys=True))
    elif not args.packet or not args.batch:cli.error('choose a batch and packet')
    elif args.action=='emit':
        pkt=pack((extension.files() if args.batch=="E" else original.originals(args.batch)).values())
        with args.packet.open('xb') as w:w.write(pkt)
        print(hashlib.sha256(pkt).hexdigest())
    else:
        if not args.input or not args.output:cli.error('choose input and output')
        meta=extension.inventory() if args.batch=="E" else original.spec(args.batch)
        incoming={}
        for f in args.input.iterdir():
            need(f.name in meta and not f.is_symlink() and f.is_file())
            if f.stat().st_size==meta[f.name]['bytes']:incoming[f.name]=f.read_bytes()
        result=decode(args.batch,args.packet.read_bytes(),incoming)
        args.output.mkdir()
        for n,b in result.items():
            with (args.output/n).open('xb') as w:w.write(b)
        print(json.dumps(dict(batch=args.batch,restored=len(result))))
