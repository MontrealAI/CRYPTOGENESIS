"""Deterministic Linux TEST archives. Prepare in an empty destination."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED

HERE=Path(__file__).resolve().parent
WHEELS={'cryptogenesis_omega-3.3.3-py3-none-any.whl':'ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff',
        'wasmtime-51.0.0-py3-none-manylinux1_x86_64.whl':'cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c'}
PROOFS=['profile.json','head.json','pins.json','history.jsonl','events.json','before.json','change.json','after.json']
PROOFS += [f'{prefix}{h}.json' for prefix in ('','seal-') for h in range(1,7)]
SOURCES=['handover.py','test_move.py','MOVE.md','test_managed.py','renew.py','discovery.py','test_discovery.py','JOIN.md','gateway.py','gatewayd.py','omega-gateway.service','GATEWAY.md','node','dashboard.py','desk.js','desk.html','sources.py','test_dashboard.py','engine.py','control.py','panel.py','enrollment.py','pack.py','exercise.py','measure.py',
         'browser.py','test_node.py','test_registration.py','test_transport.py','smoke.sh','RUN-EN.html','RUN-FR.html','VALIDATE-EN.html','VALIDATE-FR.html','README.md']


def sha(b):
    return sha256(b).hexdigest()


def pack(path,files,manifest,compress=False):
    files[manifest]=''.join(f'{sha(files[k])}  {k}\n' for k in sorted(files)).encode()
    with ZipFile(path,'x') as z:
        for name,raw in sorted(files.items()):
            info=ZipInfo(name)
            info.external_attr=0o100600<<16
            info.create_system=3
            if compress:
                info.compress_type=ZIP_DEFLATED
            z.writestr(info,raw)
    print(sha(path.read_bytes()),path.name)


def build(a):
    if a.proof:
        files={name:(a.source/name).read_bytes() for name in PROOFS}
        pack(a.out,files,'SHA256SUMS',True)
        return
    files={name:(HERE/name).read_bytes() for name in SOURCES}
    if getattr(a,'network',None) or getattr(a,'network_sha256',None):
        if not (a.network and a.network_sha256):
            raise ValueError('approved network and independent SHA-256 required')
        import sys
        sys.path.insert(0,str(HERE))
        from discovery import validate, codec
        raw=a.network.read_bytes()
        if sha(raw)!=a.network_sha256:
            raise ValueError('wrong network')
        validate(codec.loads(raw))
        files['network.json']=raw
    for name,pin in WHEELS.items():
        raw=(a.source/name).read_bytes()
        if sha(raw)!=pin:
            raise ValueError('wheel pin')
        files['wheels/'+name]=raw
    proof=HERE/'node-test-evidence.zip'
    if sha(proof.read_bytes())!=(HERE/'evidence.sha256').read_text().split()[0]:
        raise ValueError('evidence digest')
    files['node-test-evidence.zip']=proof.read_bytes()
    files['evidence.sha256']=(HERE/'evidence.sha256').read_bytes()
    with ZipFile(proof) as z:
        if sorted(z.namelist())!=sorted(PROOFS+['SHA256SUMS']):
            raise ValueError('unexpected evidence')
        for name in z.namelist():
            files['sample/'+name]=z.read(name)
    pack(a.out,files,'KIT.sha256')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--proof',action='store_true')
    p.add_argument('--network',type=Path)
    p.add_argument('--network-sha256')
    build(p.parse_args())
