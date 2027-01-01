"""From a directory outside the repository, run python -IB installed.py TARGET LAB PROOFS."""
from pathlib import Path
import sys,json
from hashlib import sha256
assert sys.flags.isolated and __debug__
target,lab,proofs=(Path(x).resolve() for x in sys.argv[1:])
sys.path.insert(0,str(target))
sys.path.insert(1,str(lab))
import cryptogenesis,sovereign_compute,qualification
from importlib import metadata
from native_trial import verify
from cryptogenesis import ledger
from sovereign_compute import native_jobs
from qualification import native_history
modules=(ledger,native_jobs,native_history)
assert all(Path(m.__file__).resolve().is_relative_to(target) for m in modules)
pins=json.loads((lab/'inputs.json').read_text())
for m in modules:
    p=Path(m.__file__).resolve()
    assert sha256(p.read_bytes()).hexdigest()==pins[str(p.relative_to(target))]
r=verify(proofs/'advance','advance')
print(json.dumps(dict(distribution=metadata.version('cryptogenesis-omega'),installed=True,
    modules=[m.__name__ for m in modules],proof=r),sort_keys=True,indent=1))
