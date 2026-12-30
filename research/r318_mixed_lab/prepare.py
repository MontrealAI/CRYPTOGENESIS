"""Prepare a derived isolated workspace from the exact public R3.18 foundation."""
import argparse
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
import sys

BASE='f36645fb058d0e0ef8cee5a93a5dda06b09229d6'
LEDGER='7c35c0c634c11ed8b716de8e0a80382775ee9483d8ed52e89df53f6aac088a29'
HERE=Path(__file__).resolve().parent
PATHS=('cryptogenesis','sovereign_compute','research/operational_sovereignty',
       'research/genesis_test/constitutional_experiment/newnet','research/genesis_test/constitutional_testnet/compute/fork-linux-x64.txt')
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--review',type=Path,required=True)
    p.add_argument('--runtime',type=Path,required=True)
    args=p.parse_args()
    review=args.review.resolve()
    runtime=args.runtime.resolve()
    runtime.mkdir(mode=0o700)
    repo=HERE.parents[1]
    # Read only files present in this checkout and verify each object against
    # the exact original tree, avoiding network fetch or mutable source reuse.
    tree=subprocess.check_output(['git','-C',str(repo),'ls-tree','-rz',BASE,'--',*PATHS])
    for entry in tree.split(b'\0'):
        if not entry:
            continue
        metadata,name=entry.split(b'\t',1)
        mode,kind,expected=metadata.decode('ascii').split()
        path=Path(name.decode('utf-8'))
        if kind!='blob' or mode not in ('100644','100755') or path.is_absolute() or '..' in path.parts:
            raise ValueError('unexpected source tree entry')
        source=repo/path
        if source.is_symlink() or not source.is_file():
            raise ValueError('exact checked-out source required: '+str(path))
        data=source.read_bytes()
        digest=sha1(b'blob '+str(len(data)).encode('ascii')+b'\0'+data).hexdigest()
        if digest!=expected:
            raise ValueError('source differs from exact base: '+str(path))
        dest=runtime/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
        if mode=='100755':
            dest.chmod(0o700)
    core=runtime/'cryptogenesis/ledger.py'
    raw=core.read_bytes()
    if sha256(raw).hexdigest()!=LEDGER:
        raise ValueError('wrong exact base ledger')
    text=raw.decode('utf-8')
    changes=[
      ('if len(governors) not in (4, 7) or set(governors)',
       'if len(governors) not in self._governor_sizes(genesis) or set(governors)'),
      ('    @staticmethod\n    def _unique_genesis_keys',
       '    def _governor_sizes(self, genesis):\n        return (4, 7)\n\n    @staticmethod\n    def _unique_genesis_keys')
    ]
    for old,new in changes:
        if text.count(old)!=1:
            raise ValueError('ambiguous integration point')
        text=text.replace(old,new)
    compile(text,str(core),'exec')
    core.write_text(text)
    for name in ('mixed_r318.py','verify.py','transport_lab.py','recovery_profile.py','verify_recovery.py','composed_lab.py','verify_composed.py','membership_lab.py','verify_membership.py'):
        (runtime/name).write_bytes((HERE/name).read_bytes())
    # Use only the pinned public archive auditor; never execute private review code.
    sys.path.insert(0,str(runtime))
    from research.operational_sovereignty.installation.review_binding import audit_review, MANIFEST
    from zipfile import ZipFile
    audit_review(review)
    source=runtime/'private-source'
    source.mkdir(mode=0o700)
    with ZipFile(review) as z:
        manifest=z.read('source/'+MANIFEST)
        (source/MANIFEST).write_bytes(manifest)
        for n in json.loads(manifest)['exact_source_sha256']:
            if Path(n).name!=n:
                raise ValueError('invalid source name')
            (source/n).write_bytes(z.read('source/'+n))
    print('Exact review verified; isolated runtime ready:',runtime)
if __name__=='__main__':
    main()
