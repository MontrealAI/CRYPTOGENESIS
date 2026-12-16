"""Build only from allowlisted inputs. No runtime directories or browser homes."""
import gzip
import base64, hashlib, io, json, lzma, os, shutil, sys, tarfile, zipfile
from pathlib import Path
from website import website
HERE=Path(__file__).resolve().parent
LIVE=HERE.parent
REPO=LIVE.parents[5]
E=LIVE/'continuous/evidence'
BASE='c90efb3ab0f0bb7a89e2908f559776d210834e67'
def sha(b):return hashlib.sha256(b).hexdigest()
def raw(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def put(f,b):
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_bytes(b)
def sample():
    def read(name,h):
        b=(E/(name+'.json.xz')).read_bytes()
        assert sha(b)==h
        return json.loads(lzma.decompress(b))
    base=read('work-settled','8cce60370670f528026549149519e1529e0875424545d973328c312839f1e618')
    tail=read('earnings-tail','8d2f5a10378392157eab8387315fcc6444af37f13027b4817964a3830d474d80')
    assert base['root']==tail['parent']
    blocks={**base['blocks'],**tail['blocks']}
    index=json.loads((E/'earnings.json').read_bytes())
    assert len(blocks)==53 and index['pins']==base['pins'] and index['events'][-1]['root']==tail['root']
    return blocks,dict(index,objects=sorted(blocks),root=tail['root'])
def tree(root):
    return sorted(p for p in root.rglob('*') if p.is_file())
def manifest(root,files):
    return ''.join(sha(p.read_bytes())+'  '+p.relative_to(root).as_posix()+'\n' for p in files)
def pack(root,output):
    with gzip.GzipFile(str(output),'wb',compresslevel=4,mtime=0) as stream, tarfile.open(fileobj=stream,mode='w') as a:
        for p in tree(root):
            i=a.gettarinfo(str(p),p.relative_to(root.parent).as_posix())
            i.uid=i.gid=i.mtime=0
            i.uname=i.gname=''
            i.mode=0o755 if p.name in ('chromium','node','run','setup','control') else 0o644
            with p.open('rb') as f:a.addfile(i,f)
def main(work,dist,commit):
    assert __debug__ and len(commit)==40
    work.mkdir()
    dist.mkdir()
    host=work/'private'
    site=work/'site'
    mirror=work/'mirror'
    inside=host/'repo'/LIVE.relative_to(REPO)
    data=b''.join((HERE/('inputs-a'+n)).read_bytes() for n in 'abc')
    assert sha(data)=='4dd4fe35163c0a7418b13a7cc8241d5d42cc90ac6223e41b116b659b99a08980'
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for folder,name in [(host/'kit','bounded'),(site,'work-client')]:
            for file,h in json.loads((E/(name+'.json')).read_bytes()).items():
                b=z.read(h)
                assert sha(b)==h and '..' not in Path(file).parts and not file.startswith('/')
                put(folder/file,b)
    blocks,index=sample()
    for k,v in blocks.items():
        b=v.encode()
        assert 'b'+base64.b32encode(bytes([1,85,18,32])+hashlib.sha256(b).digest()).decode().lower().rstrip('=')==k
        for dest in [site,mirror]: put(dest/'ipfs'/k,b)
    (mirror/'index.json').write_bytes(raw(index))
    session=raw(dict(pins=index['pins'],source='e555d866a85fbebf918fcf0761ec62bbf0dba388',launch='pq-only-valueless-v1',
                     rounds='standard-dual-pq-rounds-v2',providers=['https://localhost:8765'],relays=['https://localhost:8765'],
                     direct=False,ice=[],purpose='continuous-test'))
    put(site/'session'/sha(session),session)
    website(site,sha(session),index['events'][-1])
    sodium=(HERE/'libsodium.so.23').read_bytes()
    assert sha(sodium)=='85e2e494494f4f50c4b6d2b4ae90e885da1bfdefd52c4cc5767fd10abff62505'
    for dest in [host,mirror]:
        put(dest/'lib/libsodium.so.23',sodium)
        put(dest/'lib/libsodium-copyright',(HERE/'libsodium-copyright').read_bytes())
        with zipfile.ZipFile(site/'core.zip') as z:z.extractall(dest/'repo')
        put(dest/'repo/port.py',(LIVE/'../../web/port.py').read_bytes())
        put(dest/'repo/pyproject.toml',(REPO/'pyproject.toml').read_bytes())
        for line in (HERE/'wheels.lock').read_text().splitlines():
            h,name=line.split()
            if dest==mirror and not name.startswith('wasmtime-'):continue
            wheel=HERE/'wheels'/name
            assert sha(wheel.read_bytes())==h
            with zipfile.ZipFile(wheel) as z:z.extractall(dest/'lib')
        put(dest/'SOURCE',('Runtime '+BASE+'\nPackaging '+commit+'\n').encode())
    for name in ('exercise.py sequence.js restart/client.js restart/service.py restart/drill.py restart/pins.py '
                 'restart/exchange.py restart/intake.py restart/memory_watch.py restart/evidence/r4/kit.json '
                 'restart/evidence/r4/service-kit.json restart/evidence/r4/native-pins.json continuous/gateway.py '
                 'continuous/ingress.py continuous/evidence/idle.json continuous/evidence/bounded.json').split():
        put(inside/name,(LIVE/name).read_bytes())
    for name in ('run','setup','control','shutdown.py','RELEASE-CHECKLIST.md','relay.py','accept.py','observe_join.py','wheels.lock','OPERATIONS.md','join-room.service'):
        put(host/name,(HERE/name).read_bytes())
    put(host/"join-room-signer.service",("\n".join("ExecStart=/opt/join-test/run resume" if s.startswith("ExecStart=") else s for s in (LIVE/"continuous/join-room-signer.service").read_text().splitlines())+"\n").encode())
    put(mirror/'mirror.py',(HERE/'mirror.py').read_bytes())
    put(mirror/'README.md',(HERE/'MIRROR.md').read_bytes())
    chrome=(HERE/'chromium').read_bytes()
    assert sha(chrome)=='78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121'
    put(host/'chromium',chrome)
    put(host/'chromium-LICENSE',(HERE/'package/LICENSE').read_bytes())
    for dest in (host,mirror,site):
        put(dest/'NOTICES.md',(HERE/'NOTICES.md').read_bytes())
        for name in ['docs/WALLET-LICENCE.md','cryptogenesis/wallet_web/jsqr-LICENSE.txt']:put(dest/Path(name).name,(REPO/name).read_bytes())
        (dest/'CONTENTS.sha256').write_text(manifest(dest,tree(dest)))
    with zipfile.ZipFile(dist/'Website.zip','w',8) as z:
        for p in tree(site):
            member=zipfile.ZipInfo(p.relative_to(site).as_posix())
            member.external_attr=0o100644 << 16
            z.writestr(member,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
    pack(host,dist/'Private-Linux-amd64.tar.gz')
    pack(mirror,dist/'Proof-Mirror-amd64.tar.gz')
    (dist/'START-HERE.md').write_text((HERE/'START-HERE.md').read_text().replace('@COMMIT@',commit))
    (dist/'SHA256SUMS').write_text(manifest(dist,tree(dist)))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
