"""Reproduce one inert pair from the frozen RC7 tree. No hosted artifact required."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from install import FILES, NODE, SOURCE, TREE, WHEEL, need, verify
from node_input import main as make_node

NAME = 'SOVEREIGN-TEST-RC7-Pair'


def build(repo, dest, work):
    def git(*args):
        return subprocess.check_output(['git','--no-replace-objects','-C',repo,*args])
    need(git('rev-parse','HEAD').strip() == SOURCE.encode() and
         git('rev-parse','HEAD^{tree}').strip() == TREE.encode() and
         not git('status','--porcelain'), 'clean RC7 software checkout')
    need(dest.is_absolute() and dest.resolve() == dest and not dest.is_relative_to(repo)
         and dest.parent.is_dir() and not os.path.lexists(dest), 'new absolute ZIP path outside checkout')
    source = repo/'research/genesis_test'
    subprocess.run([sys.executable,'-B',source/'constitutional_testnet/build_installed.py',
                    work/'wheel'], check=True)
    make_node(repo, SOURCE, work/'node')
    subprocess.run(['node','build.mjs',work/'browser'],cwd=repo/'wallet-adapters/browser',check=True)
    prefix = work/'browser'/('SOVEREIGN-WALLET-'+SOURCE[:12]+'-browser')
    files = {WHEEL: (work/'wheel'/WHEEL).read_bytes(), NODE: (work/'node'/NODE).read_bytes(),
             'install.py': (HERE/'install.py').read_bytes(), 'START.md': (HERE/'START.md').read_bytes(),
             'check_desktop.py': (source/'rc5_outbox_review/check_desktop.py').read_bytes(),
             'WALLET-LICENCE.md': git('show',SOURCE+':docs/WALLET-LICENCE.md'),
             'wallet.html': prefix.with_suffix('.html').read_bytes(),
             'relay.html': prefix.with_name(prefix.name+'-relay.html').read_bytes(),
             'SOURCE': (SOURCE+'\n').encode(), 'TREE': (TREE+'\n').encode()}
    need(sorted(files)==FILES and not git('status','--porcelain'), 'input inventory')
    files['SHA256SUMS'] = ''.join(sha256(files[n]).hexdigest()+'  '+n+'\n' for n in FILES).encode()
    temp = work/'payload.zip'
    with ZipFile(temp,'x') as z:
        for name, data in sorted(files.items()):
            entry = ZipInfo(NAME+'/'+name)
            entry.create_system = 3
            entry.external_attr = 0o100600 << 16
            z.writestr(entry, data)
    with ZipFile(temp) as z:
        z.extractall(work/'extracted')
    verify(work/'extracted'/NAME)
    payload = temp.read_bytes()
    with dest.open('xb') as output:
        output.write(payload)
    print(sha256(payload).hexdigest(),dest.name)


if __name__ == '__main__':
    need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize and
         len(sys.argv)==3, 'python3 -IB build.py CHECKOUT NEW_ABSOLUTE_ZIP')
    os.umask(0o077)
    with TemporaryDirectory() as scratch:
        build(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]), Path(scratch))
