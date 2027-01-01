"""Paired E timing and conditional cost sensitivity. No procurement or payments."""
from pathlib import Path
from statistics import median
from itertools import combinations
import time,json,bz2,zlib,struct,hashlib
import extension
D=Path(__file__).resolve().parent
def require(ok):
    if not ok:raise ValueError('independent check')
def product(i,b):
    acc=0
    while i:
        if i%2:acc ^= b
        i//=2
        b*=2
        if b>255:b ^= 285
    return acc
TABLE=[bytes(product(i,b) for b in range(256)) for i in range(256)]
def integer(b):return int.from_bytes(b,'little')
def encode(values,enc):
    blocks=[enc(v,9) for v in values]
    a,b=sorted(map(len,blocks),reverse=True)[:2]
    u=v=0
    for i,block in enumerate(blocks,1):
        u ^= integer(block)
        v ^= integer(block.translate(TABLE[i]))
    return struct.pack('>II',a,b)+u.to_bytes(a,'little')+v.to_bytes(a,'little')[:b]
def repair(packet,received,codec,meta):
    # Test harness for the fixed public corpus, no arbitrary file or executable inputs.
    require(set(received)<=set(meta) and len(packet)>=8)
    a,b=struct.unpack('>II',packet[:8])
    require(len(packet)==8+a+b and 0<b<=a<=max(m['bytes'] for m in meta.values())+1024)
    def intact(n,data):
        return len(data)==meta[n]['bytes'] and hashlib.sha256(data).hexdigest()==meta[n]['sha256']
    p=integer(packet[8:8+a])
    q=integer(packet[8+a:])
    absent=[]
    complete={}
    for i,n in enumerate(meta,1):
        if n not in received or not intact(n,received[n]):
            absent.append((i,n))
            continue
        complete[n]=received[n]
        stream=codec.compress(received[n],9)
        p^=integer(stream)
        q^=integer(stream[:b].translate(TABLE[i]))
    require(len(absent)<=2 and p.bit_length()<=8*a)
    if absent:
        if len(absent)==1:
            plans=[(p,)]
        else:
            (i,_),(j,_)=absent
            low=p.to_bytes(a,'little')[:b]
            inv=TABLE[i^j].index(1)
            second=integer((q^integer(low.translate(TABLE[i]))).to_bytes(b,'little').translate(TABLE[inv]))
            first=second^integer(low)
            plans=[(p^second,second),(first,p^first)]
        for plan in plans:
            trial={}
            for (_,name),bits in zip(absent,plan):
                try:
                    reader=codec.BZ2Decompressor() if codec==bz2 else codec.decompressobj()
                    body=reader.decompress(bits.to_bytes(a,'little'),meta[name]['bytes']+1)
                    if not reader.eof or any(reader.unused_data) or not intact(name,body):break
                except (zlib.error,OSError,EOFError):break
                trial[name]=body
            if len(trial)==len(absent):
                complete.update(trial)
                break
    require(len(complete)==len(meta))
    require(encode([complete[n] for n in meta],codec.compress)==packet)
    return complete
def trial(codec,files,meta):
    t=time.process_time_ns()
    packet=encode(files.values(),codec.compress)
    production=time.process_time_ns()-t
    def reject(test,data):
        try:repair(test,data,codec,meta)
        except ValueError:return
        raise ValueError('missing refusal')
    t=time.process_time_ns()
    require(repair(packet,files,codec,meta)==files)
    for name in files:require(repair(packet,{n:f for n,f in files.items() if n!=name},codec,meta)==files)
    for a,b in combinations(files,2):
        rest={n:f for n,f in files.items() if n not in [a,b]}
        for data in (rest,{**rest,a:files[a][:-1]},{**rest,a:bytes(len(files[a])),b:bytes(len(files[b]))}):
            require(repair(packet,data,codec,meta)==files)
    for loss in combinations(files,3):reject(packet,{n:f for n,f in files.items() if n not in loss})
    reject(packet,{**files,'extra':b''})
    reject(packet[:-1],files)
    reject(packet[:-1]+bytes([packet[-1]^1]),files)
    checks=time.process_time_ns()-t
    return dict(production_ns=production,tests_ns=checks,total_ns=production+checks,bytes=len(packet),sha256=hashlib.sha256(packet).hexdigest())
def paired():
    known=json.loads((D/'next.json').read_bytes())
    files=extension.files();meta=extension.inventory()
    seen={'zlib9':[],'bz2':[]}
    for order in [(zlib,bz2),(bz2,zlib),(zlib,bz2)]:
        for codec in order:
            k='bz2' if codec==bz2 else 'zlib9'
            row=trial(codec,files,meta)
            require(row['bytes']==known['byte_controls'][k]['trimmed'])
            if k=='bz2':require(row['sha256']==known['packet_sha256'])
            seen[k].append(row)
    return seen
if __name__=='__main__':print(json.dumps(paired(),sort_keys=True,indent=2))
