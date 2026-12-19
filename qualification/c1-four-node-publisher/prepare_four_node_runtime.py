#!/usr/bin/env python3
"""Stage already-authenticated signer-free C1 TEST bytes. No execution/activation."""
import argparse,hashlib,io,json,os,platform,re,shutil,subprocess,tarfile,tempfile,zipfile
from pathlib import Path
S='5561e9c6d8d85562218807a9cf3d24bf219432152a29673cb5278d846ca0deae'
B='c88a8da4f89a7eade1762e124adaed100fa918ed9a7a2625dc7b5420de7a92c4'
I='f54078271eb8fa8714776fb7245a40fd6ae721e3141df060e367e3bb60342b16'
SOURCE='SOVEREIGN-C1-Four-NODE-Source-Bound-UNSIGNED.zip'
NAMES={SOURCE, 'B2.tar.gz','REDISTRIBUTION-DECISION.json','REDISTRIBUTION-NOTICES.txt',
       'B2-LICENSE-INVENTORY.json','prepare_four_node_runtime.py','MANIFEST.json'}

def need(ok,why):
    if not ok:raise SystemExit('HOLD: '+why)
def h(data): return hashlib.sha256(data).hexdigest()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--verified-sha256',required=True)
    p.add_argument('archive',type=Path)
    p.add_argument('destination',type=Path)
    a=p.parse_args()
    need(os.getuid()!=0 and platform.machine()=='x86_64' and
         platform.freedesktop_os_release().get('ID')=='ubuntu' and
         platform.freedesktop_os_release().get('VERSION_ID')=='24.04','require non-root Ubuntu 24.04 x86-64')
    os.umask(0o077)
    data=a.archive.read_bytes()
    need(re.fullmatch(r'[0-9a-f]{64}',a.verified_sha256) and h(data)==a.verified_sha256,
         'use externally verified publisher digest, not an embedded checksum')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        need(len(z.namelist())==len(NAMES) and set(z.namelist())==NAMES,'unexpected outer members')
        m=json.loads(z.read('MANIFEST.json')); members=m['members']
        need(set(members)==NAMES-{'MANIFEST.json'} and m['source_archive_sha256']==S and
             m['base_runtime_sha256']==B and m['source_ref']=='refs/heads/test/four-node-operational-publisher','unexpected source/runtime pin')
        for n,d in members.items():need(h(z.read(n))==d,'outer member digest differs: '+n)
        b=z.read('B2.tar.gz');s=z.read(SOURCE)
        need(h(b)==B and h(s)==S,'base runtime or C1 source bytes differ')
        with tempfile.TemporaryDirectory(dir=a.destination.parent) as tmp:
            work=Path(tmp)
            with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as t:t.extractall(work,filter='data')
            base=work/'B1'
            need(h((base/'FILES.sha256').read_bytes())==I,'B2 inventory does not match')
            subprocess.run(['sha256sum','--quiet','-c','FILES.sha256'],cwd=base,check=True)
            shutil.copyfile(base/'FILES.sha256',base/'B2-ORIGINAL-FILES.sha256')
            for f in ['nodectl','bootstrap.mjs']:(base/f).unlink()
            with zipfile.ZipFile(io.BytesIO(s)) as src:
                need(len(src.namelist())==24,'unexpected four-NODE source inventory')
                lock=src.read('FILES.sha256')
                rows=dict(line.split('  ',1)[::-1] for line in lock.decode('ascii').splitlines())
                need(len(rows)==23 and set(src.namelist())==set(rows)|{'FILES.sha256'},'reviewed source members differ')
                for name,d in rows.items():
                    need(re.fullmatch(r'[A-Za-z0-9._-]{1,128}',name) and name not in {'.','..'} and h(src.read(name))==d,'reviewed source member mismatch')
                    (base/name).write_bytes(src.read(name))
                (base/'C1-SOURCE-FILES.sha256').write_bytes(lock)
            (base/'FILES.sha256').unlink()
            for name in ('MANIFEST.json','REDISTRIBUTION-DECISION.json','REDISTRIBUTION-NOTICES.txt','B2-LICENSE-INVENTORY.json'):
                (base/name).write_bytes(z.read(name))
            a.destination.mkdir(mode=0o700)
            try:
                for file in base.iterdir():file.rename(a.destination/file.name)
            except BaseException:
                shutil.rmtree(a.destination)
                raise
    print('STAGED ONLY. No NODE, route, consensus, signer, AWS or public service started.')
