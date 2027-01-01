"""Invoke only the exact #449 R6 producer with a different test cohort, never change the original."""
from pathlib import Path
from hashlib import sha256
import sys,subprocess,tempfile,shutil
lab,root,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
p=lab/'dispatch.cjs'
assert sha256(p.read_bytes()).hexdigest()=='3677fa1f3bf2f5cd1ff241516e4105aa5523ee808072dd4a30dba81555f2d31a'
seed=int(sha256(b'ad3d11c4138182a0e8a56f9d31ce876d1a53f449/coverage/unseen/01').hexdigest()[:8],16)
text=p.read_text().split('const cohorts=[')[0]+f'console.log(JSON.stringify(run({seed},{{primary:true}})));fs.closeSync(tape);'
with tempfile.TemporaryDirectory() as d:
    prog=Path(d)/'run.cjs'
    prog.write_text(text)
    shutil.copy(lab/'design.md',d)
    subprocess.run(['node',prog,root,out],check=True)
