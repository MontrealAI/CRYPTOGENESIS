"""No signing capability. Construct, verify or recover a pinned historical range."""
import argparse, gzip, hashlib, io, json, lzma, tarfile, time, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def order(batch):
    raw = (ROOT/'work.json').read_bytes()
    if sha(raw) != '4941082d0f9dd118fda81a9e14f6bf72f40b2d2ba1b006a063aed9243ece5c3e':
        raise ValueError("inventory changed")
    w = json.loads(raw)
    return {n:w['files'][n] for n in w['batches'][batch]}

def parity(files, width):
    bits = 0
    for data in files.values():
        bits ^= int.from_bytes(data, 'little')
    return bits.to_bytes(width, 'little')

def valid(data, meta):
    return type(data) == bytes and len(data) == meta['bytes'] and sha(data) == meta['sha256']

def restore(batch, shard, files):
    expected = order(batch)
    width = max(row['bytes'] for row in expected.values())
    if set(files) - set(expected) or type(shard) != bytes or len(shard) != width:
        raise ValueError("wrong inventory or recovery size")
    valid_files = {n:files[n] for n,m in expected.items() if valid(files.get(n),m)}
    missing = set(expected)-set(valid_files)
    if len(missing) > 1:
        raise ValueError("retrieve another original before attempting recovery")
    if missing:
        name, = missing
        info = expected[name]
        candidate = parity({**valid_files,'shard':shard},width)[:info['bytes']]
        if not valid(candidate, info):
            raise ValueError("reconstruction rejected")
        valid_files[name] = candidate
    if parity(valid_files,width) != shard:
        raise ValueError("recovery bytes inconsistent")
    return {k:valid_files[k] for k in expected}

def archive(files, fmt):
    out = io.BytesIO()
    if fmt == 'zip':
        with zipfile.ZipFile(out,'w') as writer:
            for n,b in files.items():
                member = zipfile.ZipInfo(n)
                member.external_attr = 0o100644 << 16
                writer.writestr(member,b,zipfile.ZIP_DEFLATED,9)
        return out.getvalue()
    with tarfile.open(fileobj=out, mode='w',format=tarfile.USTAR_FORMAT) as writer:
        for n,b in files.items():
            m = tarfile.TarInfo(n)
            m.size = len(b)
            writer.addfile(m,io.BytesIO(b))
    data = out.getvalue()
    if fmt == 'tar.gz':
        return gzip.compress(data,compresslevel=9,mtime=0)
    if fmt == 'tar.xz':
        return lzma.compress(data,preset=6)
    raise ValueError("unknown format")

def produce(batch, source, target, learned=None):
    files = {n:(source/n).read_bytes() for n in order(batch)}
    if not all(valid(files[n],m) for n,m in order(batch).items()):
        raise ValueError("input identity mismatch")
    target.mkdir()
    timing = {}
    candidates = {}
    for method in dict.fromkeys(([learned] if learned else ['tar.xz'])+['tar.gz','zip']):
        start = time.process_time_ns()
        data = archive(files,method)
        timing[method] = dict(cpu_ns=time.process_time_ns()-start,bytes=len(data),sha256=sha(data))
        candidates[method] = data
    selected = min(candidates,key=lambda k:len(candidates[k]))
    shard = parity(files,max(map(len,files.values())))
    (target/('records.'+selected)).write_bytes(candidates[selected])
    (target/'repair.xor').write_bytes(shard)
    return dict(method=selected,attempts=timing,prior=learned,shard=sha(shard))

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('batch',choices=['H05','H10','H15'])
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path,help='fresh directory')
    p.add_argument('--repair',type=Path,help='repair.xor for this batch')
    a = p.parse_args()
    if a.repair:
        incoming = {n:(a.input/n).read_bytes() for n in order(a.batch) if (a.input/n).is_file()}
        repaired = restore(a.batch,a.repair.read_bytes(),incoming)
        a.output.mkdir()
        for n,b in repaired.items():
            (a.output/n).write_bytes(b)
        print(json.dumps(dict(verified=len(repaired),batch=a.batch)))
    else:
        print(json.dumps(produce(a.batch,a.input,a.output)))
