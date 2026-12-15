"""Build the unsigned Linux x86-64 operator archive from the exact verified inputs."""
import argparse
from hashlib import sha256
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
WHEELS = {
    'cryptogenesis_omega-3.3.3-py3-none-any.whl':'ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff',
    'wasmtime-51.0.0-py3-none-manylinux1_x86_64.whl':'cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c',
}


def sha(raw):
    return sha256(raw).hexdigest()


def verify(raw,digest):
    if sha(raw)!=digest:
        raise ValueError('wrong package input '+digest)
    return raw


def build(a):
    members = {}
    for line in (HERE/'SHA256SUMS').read_text().splitlines():
        digest,name = line.split()
        verify((HERE/name).read_bytes(),digest)
    for name in ('edge.py','worker.py','publish.py','volume.py','audit.py','cohort.py','wallet.css','app.mjs','finality.mjs','APP.sha256',
                 'h7-rounds.zip','PILOT.md'):
        members['community/'+name] = (HERE/name).read_bytes()
    for name in ('install-linux','RUNBOOK.md'):
        members[name] = (HERE/name).read_bytes()
    for name,digest in WHEELS.items():
        members['wheels/'+name] = verify((a.wheels/name).read_bytes(),digest)
    for name,digest in [('index.html','e33db7f03ccccb3f5a7b5cefdd3bb4270b9b3843ecd6f8d76147d8235afb0847'),
                        ('style.css','33c2a70d3f72f4bae1395c152d277d2cf158b856374aa3c8ce7ca6e2ab585944'),
                        ('seat-h7.zip','ff996f8a32c4fb0895e0dbe1550b5af57a729a9bc577428a13031ceb6c679b61')]:
        members[name] = verify((HERE.parent/name).read_bytes(),digest)
    members['app.js'] = verify(a.js.read_bytes(),(HERE/'APP.sha256').read_text().split()[0])
    members['checker-template.html'] = verify(a.js.with_name('checker-template.html').read_bytes(),
        (HERE/'CHECKER.sha256').read_text().split()[0])
    for package in ('@noble/ciphers','@noble/curves','@noble/hashes','@noble/post-quantum','@scure/bip39'):
        members['notices/'+package.replace('/','-')+'.txt'] = (a.browser/'node_modules'/package/'LICENSE').read_bytes()
    members['notices/WALLET-LICENCE.md'] = verify((HERE.parents[2]/'docs/WALLET-LICENCE.md').read_bytes(),
        'b4949cf03f791f4adfdc65b9c0277222468ba8c5a5d0a4225d637346e5639207')
    dist = distribution('h11')
    sources = sorted(dist.locate_file('h11').glob('*.py'))
    verify(b''.join(s.name.encode()+b'\0'+s.read_bytes() for s in sources),
           'e577fb0742b14b529fbe10157e88e7bdacf59c9dfa8982e6082a20ff8202f2e8')
    for f in sources:
        members['vendor/h11/'+f.name] = f.read_bytes()
    members['notices/h11.txt'] = verify(next(p.locate() for p in dist.files if p.name=='LICENSE.txt').read_bytes(),
        '37db5bb85926db28a427a25867f10b1232003aea1be69ccb851138adb8e6f361')
    members['KIT.sha256'] = ''.join(f'{sha(members[k])}  {k}\n' for k in sorted(members)).encode()
    with ZipFile(a.output,'x') as z:
        for name,data in sorted(members.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100600 << 16
            z.writestr(entry,data)
    print(sha(a.output.read_bytes()),a.output.name)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('wheels','browser','js','output'):
        p.add_argument(key,type=Path)
    build(p.parse_args())
