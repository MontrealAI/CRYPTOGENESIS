"""Launch source qualification against the installed wheel, without adding checkout modules to sys.path."""
from pathlib import Path
import runpy,sys,subprocess,qualification
if not sys.flags.isolated or sys.flags.optimize:
    raise RuntimeError('use python -I without -O')
if subprocess.check_output(['git','status','--porcelain']):
    raise RuntimeError('use a clean checkout')
from cryptogenesis import ledger
from sovereign_compute import forks
for mod in (ledger,forks):
    if not Path(mod.__file__).is_relative_to(sys.prefix):
        raise RuntimeError('unexpected runtime')
    print(mod.__file__,file=sys.stderr)
qualification.__path__=[str(Path('qualification').resolve()),*qualification.__path__]
runpy.run_module('qualification.forks.governed',run_name='__main__')
