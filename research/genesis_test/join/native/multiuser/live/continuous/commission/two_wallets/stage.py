"""Copy only reviewed public TEST source inputs. No keys, previously run state or network."""
from pathlib import Path
import hashlib
import json
import os
import sys

here = Path(__file__).resolve().parent
repo, output = map(Path,sys.argv[1:])
os.umask(0o077)
plan = []
for target, name, expected in json.loads((here/'inputs.json').read_bytes()):
    base = here if name.startswith('@/') else repo.resolve()
    path = (base/name.removeprefix('@/')).resolve(strict=True)
    if not path.is_relative_to(base) or Path(target).is_absolute() or '..' in Path(target).parts:
        raise ValueError('Input outside source tree')
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError('Review changed input '+name)
    plan.append((target,data))
output.mkdir()
for target,data in plan:
    dest = output/target
    dest.parent.mkdir(exist_ok=True,parents=True)
    with dest.open('xb') as f:
        f.write(data)
print(len(plan),'pinned inputs staged')
