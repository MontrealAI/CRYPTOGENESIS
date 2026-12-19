"""Run against the extracted, verified artifact in an empty, disposable directory."""
from pathlib import Path
import runpy
import sys

tests = Path(__file__).resolve().parent
entry = Path(sys.argv[1]).resolve()
sys.argv = [str(entry), sys.argv[2], 'check', 'disabled']
scope = runpy.run_path(str(entry))
for script in ('budget.py', 'frames.py', 'admission.py'):
    exec(compile((tests/script).read_bytes(), script, 'exec'), scope)
if list(Path.cwd().iterdir()):
    raise ValueError('unexpected validator state')
