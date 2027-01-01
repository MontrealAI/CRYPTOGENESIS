"""Recreate a public, verification-only dependency tree from three immutable CRYPTOGENESIS commits.
Private sources, wallets and historical archives are unnecessary for proof replay.
"""
from hashlib import sha256
from pathlib import Path
import sys,subprocess
BASE='f36645fb058d0e0ef8cee5a93a5dda06b09229d6'
LAB='8fe4878ebf2d8ec06cbbf18bbf48dddf0c00e264'
CENTURY='773610fd190765da81d03cad25b6ef96e398db68'
ADAPTERS={
    'verify_millennium_prefix.py':'b8d9ebd237f57ef041207190aab52273a712d255ee7c0b27c759e08a114e1d50',
    'verify_native_round.py':'e7306e1dfcab679faa1796f4d2e96443bd0284178eb9d96da966adf743a7b911',
    'millennium_lab.py':'df84a52f79508c2a9d4154e222fb598c46e0b4383922567063b4647baf35a7ae',
    'century_lab.py':'6c04b4a55e0201cf0ece7c55933070187538ee64b814c510d2dea43dc2393c13',
    'membership_lab.py':'fc11688a88a6548863a834df6c18d024739c145587cbb7fd83551b83ab18cac7',
    'transport_lab.py':'1dd8ff54d1ac6c494f4eab57ed2e68c6395e5827b7e3c83f286371b3e0c27db9',
    'composed_lab.py':'df7226a6e863eb5105b208b1ae1b5279b5bfa07e4cc001754cbfc259085c7378',
    'recovery_profile.py':'c5a70b9bb37647d2d1bd343914d659babc8dda606b4f8742033f63bfb4fdd5ae',
    'mixed_r318.py':'73002d160ab1f21e09bc01a52b32fc406b7b211c05e310261ad68ee75eedb8f6'
}
def adapt(b):
    if sha256(b).hexdigest()!='7c35c0c634c11ed8b716de8e0a80382775ee9483d8ed52e89df53f6aac088a29':
        raise ValueError('wrong original ledger')
    # Exact two-line integration hook specified by the published prepare.py.
    b=b.replace(b'if len(governors) not in (4, 7) or set(governors)',
                b'if len(governors) not in self._governor_sizes(genesis) or set(governors)')
    marker=b'    @staticmethod\n    def _unique_genesis_keys'
    b=b.replace(marker,b'    def _governor_sizes(self, genesis):\n        return (4, 7)\n\n'+marker)
    if sha256(b).hexdigest()!='5dc04e368d1d13022c14bf10addf37ca78e68a2da2fdd2709f13c0bc8faad500':
        raise ValueError('wrong mixed laboratory hook')
    return b
def install(repo,out):
    def git(*args):return subprocess.check_output(['git','-C',str(repo),*args])
    if out.exists():raise ValueError('destination must be new')
    for revision in (BASE,LAB,CENTURY):
        if git('rev-parse','--verify',revision+'^{commit}').decode().strip()!=revision:raise ValueError(revision)
    out.mkdir(mode=0o700)
    roots=['cryptogenesis','sovereign_compute','research/operational_sovereignty',
           'research/genesis_test/constitutional_experiment/newnet','qualification/chained_peer.py',
           'qualification/distributed_peer.py','qualification/round_transcript.py']
    files=git('ls-tree','-rz',BASE,'--',*roots).split(b'\x00')
    for entry in files:
        if not entry:continue
        meta,relative=entry.split(b'\t',1)
        mode,kind,oid=meta.decode('ascii').split()
        path=Path(relative.decode())
        if path.is_absolute() or '..' in path.parts or mode not in ('100644','100755') or kind!='blob':
            raise ValueError('invalid path')
        if path.suffix not in {'.py','.js','.cjs','.json','.wat'}:continue
        destination=out/path
        destination.parent.mkdir(exist_ok=True,parents=True)
        content=git('cat-file','blob',oid)
        if path.as_posix()=='cryptogenesis/ledger.py':content=adapt(content)
        destination.write_bytes(content)
    contract=out/'sovereign_compute/contracts/multi_asset.wat'
    if sha256(contract.read_bytes()).hexdigest()!='21db0acb89f69fefa8f4c1a0f80e031051b2d4bd4fae448e3b1a9d05826ecbd4':
        raise ValueError('wrong contract source')
    for filename,digest in ADAPTERS.items():
        rev=CENTURY if filename in {'century_lab.py','verify_millennium_prefix.py','verify_native_round.py','millennium_lab.py'} else LAB
        content=git('show',rev+':research/r318_mixed_lab/'+filename)
        if sha256(content).hexdigest()!=digest:raise ValueError(filename)
        (out/filename).write_bytes(content)
if __name__=='__main__':install(*map(Path,sys.argv[1:]))
