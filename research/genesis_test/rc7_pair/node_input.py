"""Regenerate an offline NODE archive in a new output directory from trusted Git."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

def check(condition, message):
    if not condition:
        raise ValueError(message)

def main(repo, commit, out):
    def git(*args): return subprocess.check_output(['git','--no-replace-objects','-C',str(repo),*args])
    def read(path): return git('show',commit+':'+path)
    def sha(data): return sha256(data).hexdigest()
    check(re.fullmatch(r'[0-9a-f]{40}',commit),'full commit required')
    check(git('cat-file','-t',commit)==b'commit\n','Git commit required')
    folder='research/genesis_test/node'
    parts='docs/continuity/node-r2'
    check(git('rev-parse',commit+':'+folder).strip()==b'5acdb54ab4a8b38a57cb538654e80eba7c85c8e4','node source tree')
    check(git('rev-parse',commit+':'+parts).strip()==b'a3d0eeaa0e8b8fa5e8e0db738ead7d5f5964eabc','wheel source tree')
    raw=b''.join(read(parts+f'/part-{i:02}') for i in range(6))
    check(sha(raw)=='66c3e1a8b9f2cd1fc60f50048a9d88232040be845309c55e627e682ed3b423f0','reassembled input')
    pinned={'cryptogenesis_omega-3.3.3-py3-none-any.whl':'ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff',
            'wasmtime-51.0.0-py3-none-manylinux1_x86_64.whl':'cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c'}
    binary='SOVEREIGN-OMEGA-NODE-v3.3.3-TEST-r11-stop1-linux-x86_64.zip'
    expected='d6432ca8eb558ba99dd910c7dc4d3b2c037524f83926cc4781fdcc5b72bab3a1'
    check(expected.encode() in read('.github/workflows/community-test-node.yml'),'workflow digest')
    out.mkdir(mode=0o700)
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            for wheel,checksum in pinned.items():
                blob=archive.read('wheels/'+wheel)
                check(sha(blob)==checksum,'wheel digest')
                (tmp/wheel).write_bytes(blob)
        with zipfile.ZipFile(io.BytesIO(git('archive','--format=zip',commit,folder))) as z:
            z.extractall(tmp)
        target=out/binary
        subprocess.run([sys.executable,'-IB',str(tmp/folder/'pack.py'),str(tmp),str(target)],check=True)
        check(sha(target.read_bytes())==expected,'final package digest')
        print(json.dumps(dict(commit=commit,package=binary,sha256=expected,wheels=pinned,bytes=target.stat().st_size,
                              scope='unsigned offline Linux x86_64 TEST observer',live=False),sort_keys=True))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('repo',type=Path)
    parser.add_argument('commit')
    parser.add_argument('out',type=Path)
    a=parser.parse_args()
    main(a.repo,a.commit,a.out)
