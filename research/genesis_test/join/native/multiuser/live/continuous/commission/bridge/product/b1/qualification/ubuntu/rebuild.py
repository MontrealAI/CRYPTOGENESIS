"""Reconstruct pinned B1 using only named public package members. Never run npm scripts."""
import concurrent.futures, hashlib, json, os, subprocess, tarfile, tempfile
from pathlib import Path

here=Path(__file__).resolve().parent
src=here.parents[1]
os.umask(0o077)
dest=Path('B1')
dest.mkdir()
dest.chmod(0o755)

def require(ok, why):
    if not ok:
        raise ValueError(why)

def read(name,pin):
    data=(here/name).read_bytes()
    require(hashlib.sha256(data).hexdigest()==pin,name)
    return json.loads(data)

def put(name,data):
    target=dest/name
    require(target.resolve().is_relative_to(dest.resolve()),name)
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as f:
        f.write(data)
    if name in ('node','nodectl'):
        target.chmod(0o700)
    elif name in ('bootstrap.mjs','README.md','FILES.sha256'):
        target.chmod(0o644)

for f in ('bootstrap.mjs','README.md','mesh.mjs','nodectl','relay.mjs'):
    put(f,(src/f).read_bytes())
for f in ('entrance.mjs','heads.mjs','relay-window.mjs'):
    put(f,(src.parent/f).read_bytes())
for f,data in read('vendor.json','8548fec4ad9e510f0622e360c134223313ce1ec190685aae9fe658be4e802fe2').items():
    put(f,data.encode())

groups={}
for path,(pkg,version,files) in read('packages.json','9a05e902acbfff11338d386978b8cfe6ab9dda3632f3133748141a4948fe9245').items():
    group=groups.setdefault((pkg,version),{})
    for f in files:
        group.setdefault(f,[]).append(path+'/'+f)
groups['node-linux-x64','24.24.0']={'bin/node':['node']}

def fetch(item):
    (name,version),members=item
    url=f'https://registry.npmjs.org/{name}/-/{name.split("/")[-1]}-{version}.tgz'
    with tempfile.TemporaryFile() as tmp:
        subprocess.run(['curl','-fsS','--retry','2','--max-time','90','--max-filesize','100000000',url],stdout=tmp,check=True)
        tmp.seek(0)
        with tarfile.open(fileobj=tmp,mode='r:gz') as archive:
            for m in archive:
                path=m.name.partition('/')[2]
                if path not in members:
                    continue
                require(m.isfile() and m.size<=150000000,path)
                data=archive.extractfile(m).read()
                for f in members.pop(path):
                    put(f,data)
        require(not members,(name,list(members)[:3]))

with concurrent.futures.ThreadPoolExecutor(6) as pool:
    list(pool.map(fetch,groups.items()))
# Match every member to the frozen reference before executing any candidate.
pins=(here/'hashes.txt').read_bytes()
require(hashlib.sha256(pins).hexdigest()=='c4a4a4fa66d04f8f51eff5d1d650cefe9a1f96bf651ec8403857109959eaf86e','member pins')
paths=sorted((p for p in dest.rglob('*') if p.is_file()),key=lambda p:bytes(p))
for p,pin in zip(paths,pins.decode().splitlines(),strict=True):
    data=p.read_bytes()
    actual=hashlib.sha256(data).hexdigest()
    if actual==pin:
        continue
    print('Member differs:',p,'actual',actual,'expected',pin,flush=True)
    if p==dest/'node':
        with tempfile.TemporaryFile() as tmp:
            subprocess.run(['curl','-fsS','--retry','2','--max-time','90','--max-filesize','100000000',
                            'https://nodejs.org/dist/v24.24.0/node-v24.24.0-linux-x64.tar.xz'],stdout=tmp,check=True)
            tmp.seek(0)
            with tarfile.open(fileobj=tmp,mode='r:xz') as runtime:
                candidate=runtime.extractfile('node-v24.24.0-linux-x64/bin/node').read()
                upstream=hashlib.sha256(candidate).hexdigest()
                print('Upstream runtime SHA256',upstream,'size',len(candidate),'npm size',len(data),flush=True)
                if upstream!=pin:
                    print('Runtime mismatch. Continue diagnostics only; inventory gate remains closed.')
                    continue
                p.write_bytes(candidate)
                print('Matched exact upstream runtime')
    elif p.name=='package.json':
        # Some package managers reserialize manifests. Accept only the frozen bytes.
        obj=json.loads(data)
        for indent in (2,4,None):
            candidate=(json.dumps(obj,indent=indent,ensure_ascii=False)+'\n').encode()
            if hashlib.sha256(candidate).hexdigest()==pin:
                p.write_bytes(candidate)
                print('Matched exact package serialization',p)
                break
inventory=subprocess.check_output(['bash','-eo','pipefail','-c','find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum'],cwd=dest)
print('Observed inventory SHA256',hashlib.sha256(inventory).hexdigest(),flush=True)
require(hashlib.sha256(inventory).hexdigest()=='8f8d62bab09cace4bce76e1fe1f37741105f5a11a5676d5794ae4917f27a99e1','inventory differs')
put('FILES.sha256',inventory)
subprocess.run(['bash','-eo','pipefail','-c','tar --sort=name --mtime=@0 --owner=0 --group=0 -cf - B1 | gzip -1n > B1.tar.gz'],check=True)
require(hashlib.sha256(Path('B1.tar.gz').read_bytes()).hexdigest()=='fc190e8124f7fda0a65d49a207de4bc328461696f7d1d18495cf13b08278b897','archive differs')
