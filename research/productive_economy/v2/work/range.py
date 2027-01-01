"""Two-erasure repair for the finite, immutable release inventory. No network or signing."""
import argparse,hashlib,json,zlib,struct
from pathlib import Path
from functools import lru_cache
ROOT=Path(__file__).resolve().parent
PIN='e618d299873bc49416ca7c64f1efcc4e26ff135f98cea98996729fa72faff176'
def digest(b):return hashlib.sha256(b).hexdigest()
def spec(batch):
    data=(ROOT/'terms.json').read_bytes()
    if digest(data)!=PIN:raise ValueError('changed terms')
    s=json.loads(data)
    if s['runtime']['zlib']!=zlib.ZLIB_RUNTIME_VERSION:raise ValueError('zlib runtime mismatch')
    return s['batches'][batch]
def mul(a,b):
    r=0
    while b:
        if b&1:r^=a
        a=(a<<1)^(285 if a&128 else 0)
        b>>=1
    return r
@lru_cache(None)
def row(k):return bytes(mul(k,i) for i in range(256))
def integer(b):return int.from_bytes(b,'little')
def scale(n,k,size):return integer(n.to_bytes(size,'little').translate(row(k)))
def fold(parts):
    p=q=0
    for key,chunk in parts:
        p^=integer(chunk);q^=integer(chunk.translate(row(key)))
    return p,q
def encode(chunks,compress=True,trim=True):
    data=[zlib.compress(b,9) if compress else b for b in chunks]
    a,b=sorted(map(len,data),reverse=True)[:2]
    if not trim:b=a
    p,q=fold(enumerate(data,1))
    return struct.pack('>II',a,b)+p.to_bytes(a,'little')+q.to_bytes(a,'little')[:b]
def valid(meta,x):
    return type(x)==bytes and len(x)==meta['bytes'] and digest(x)==meta['sha256']
def originals(batch):
    out={}
    for n,m in spec(batch).items():
        p=ROOT/'inputs'/batch/n
        if not p.is_file() or p.is_symlink():raise ValueError(n)
        x=p.read_bytes()
        if not valid(m,x):raise ValueError(n)
        out[n]=x
    return out
def build(batch):
    return encode(originals(batch).values())
def inflate(b,m):
    stream=zlib.decompressobj()
    try:x=stream.decompress(b,m['bytes']+1)
    except zlib.error as err:raise ValueError('decompression refused') from err
    if not stream.eof or any(stream.unused_data) or not valid(m,x):raise ValueError('invalid restoration')
    return x
def recover(batch,packet,available):
    """Only 'available', frozen commitments and the packet are read. No input directory access."""
    m=spec(batch)
    if set(available)-set(m) or type(packet)!=bytes or len(packet)<8:raise ValueError('bad input')
    a,b=struct.unpack('>II',packet[:8])
    if not 0<b<=a<=max(v['bytes'] for v in m.values())+1024 or len(packet)!=8+a+b:raise ValueError('invalid framing')
    good={n:available[n] for n in m if valid(m[n],available.get(n))}
    keys={j:n for j,n in enumerate(m,1)}
    lost=[j for j,n in keys.items() if n not in good]
    if len(lost)>2:raise ValueError('another original needed')
    p=integer(packet[8:8+a]);q=integer(packet[8+a:])
    x,y=fold((j,zlib.compress(good[n],9)) for j,n in keys.items() if n in good)
    p^=x
    if p.bit_length()>8*a:raise ValueError('invalid width')
    if len(lost)==2:
        i,j=lost
        mask=(1<<(8*b))-1
        inv=row(i^j).index(1)
        # Any unpaired suffix belongs to the unique longest record.
        v=scale(q^(y&mask)^scale(p&mask,j,b),inv,b)
        w=(p&mask)^v
        suffix=p&~mask
        for left,right in ((v|suffix,w),(v,w|suffix)):
            try:
                vals={keys[k]:inflate(val.to_bytes(a,'little'),m[keys[k]]) for k,val in [(i,left),(j,right)]}
            except ValueError:continue
            good.update(vals)
            break
        else:raise ValueError('pair inconsistent')
    elif lost:
        n=keys[lost[0]]
        good[n]=inflate(p.to_bytes(a,'little'),m[n])
    out={n:good[n] for n in m}
    if encode(out.values())!=packet:raise ValueError('packet mismatch')
    return out
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('batch',choices=['A','B','C'])
    cli.add_argument('operation',choices=['emit','restore'])
    cli.add_argument('packet',type=Path)
    cli.add_argument('--input',type=Path)
    cli.add_argument('--output',type=Path)
    a=cli.parse_args()
    if a.operation=='emit':
        raw=build(a.batch)
        with a.packet.open('xb') as f:f.write(raw)
        print(json.dumps({'sha256':digest(raw),'bytes':len(raw)}))
    else:
        if not a.input or not a.output or not a.input.is_dir():cli.error('need --input and --output')
        inv=spec(a.batch);current={}
        for p in a.input.iterdir():
            if p.name not in inv or p.is_symlink() or not p.is_file():raise ValueError('unexpected file')
            if p.stat().st_size==inv[p.name]['bytes']:current[p.name]=p.read_bytes()
        out=recover(a.batch,a.packet.read_bytes(),current)
        a.output.mkdir()
        for n,b in out.items():
            with (a.output/n).open('xb') as f:f.write(b)
        print(json.dumps(dict(files=len(out),restored=[n for n,b in out.items() if b!=current.get(n)])))
