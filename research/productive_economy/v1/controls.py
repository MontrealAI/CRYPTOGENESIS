"""Retrospective controls on public H15. Does not change any acceptance condition.

Run with Python 3.12 and a local zstd CLI. Evaluates xz-6 and xz-6-extreme in
chronological and name order, plus bzip2-9 and Zstandard-19. All use identical
USTAR members. Zstandard and bzip2 are informative only, outside the fixed
archive format menu. Timing is host dependent. Retrieval treats one missing
uncompressed file as one full transfer, ignoring request overhead.
"""
import bz2, hashlib, io, json, lzma, resource, subprocess, tarfile, time
from pathlib import Path

base=Path(__file__).resolve().parent
sha=lambda b: hashlib.sha256(b).hexdigest()
def require(value):
    if not value:
        raise ValueError('invalid public input or failed restoration')

def tar(files):
    data=io.BytesIO()
    with tarfile.open(mode='w',fileobj=data,format=tarfile.USTAR_FORMAT) as archive:
        for name,raw in files:
            header=tarfile.TarInfo(name)
            header.size=len(raw)
            archive.addfile(header,io.BytesIO(raw))
    return data.getvalue()

def zstd(raw, decompress=False):
    return subprocess.run(['zstd','-q','-T1','-d' if decompress else '-19','-c'],
                          input=raw,capture_output=True,check=True).stdout

def timer():
    child=resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time_ns()+round((child.ru_utime+child.ru_stime)*1e9)

def run():
    inputs=(base/'work.json').read_bytes()
    require(sha(inputs)=='4941082d0f9dd118fda81a9e14f6bf72f40b2d2ba1b006a063aed9243ece5c3e')
    spec=json.loads(inputs)
    controls={'xz6':(lambda b:lzma.compress(b,preset=6),lzma.decompress),
              'xz6e':(lambda b:lzma.compress(b,preset=6|lzma.PRESET_EXTREME),lzma.decompress),
              'bz2':(bz2.compress,bz2.decompress),'zstd19':(zstd,lambda b:zstd(b,True))}
    out=dict(scope='Retrospective controls, no alteration of frozen acceptance, no financial or operational authority.',
             zstd=subprocess.check_output(['zstd','--version'],text=True).strip(),batches={})
    for batch,names in spec['batches'].items():
        files=[(k,(base/'public'/k).read_bytes()) for k in names]
        require(all(sha(b)==spec['files'][k]['sha256'] for k,b in files))
        lengths=[len(b) for k,b in files]
        shard=max(lengths)
        row=dict(records=len(files),source_bytes=sum(lengths),recovery_bytes=shard,
                 direct_redownload_min=min(lengths),direct_redownload_max=max(lengths),
                 one_redownload_strictly_cheaper=sum(n<shard for n in lengths),methods={})
        for order,members in [('height',files),('name',sorted(files))]:
            blob=tar(members)
            for method,(compress,decompress) in controls.items():
                start=timer()
                data=compress(blob)
                cpu=timer()-start
                require(decompress(data)==blob)
                row['methods'][method+'_'+order]=dict(bytes=len(data),sha256=sha(data),compression_cpu_ns=cpu)
        out['batches'][batch]=row
    rows=list(out['batches'].values())
    out['bytes_per_method']={k:sum(r['methods'][k]['bytes'] for r in rows) for k in rows[0]['methods']}
    out['smallest_fixed']=min(out['bytes_per_method'],key=out['bytes_per_method'].get)
    out['smallest_xz']=min((k for k in out['bytes_per_method'] if k.startswith('xz')),key=out['bytes_per_method'].get)
    out['direct_strictly_cheaper']=sum(r['one_redownload_strictly_cheaper'] for r in rows)
    out['max_extra_bytes_vs_one_smallest_retrieval']=sum(r['recovery_bytes']-r['direct_redownload_min'] for r in rows)
    return out

if __name__=='__main__':
    print(json.dumps(run(),indent=1,sort_keys=True))
