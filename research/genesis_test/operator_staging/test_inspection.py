"""Run on a verified #269 candidate directory. Mutations use a private copy."""
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_candidate import inspect

source = Path(sys.argv[1])
inspect(source)
with tempfile.TemporaryDirectory() as tmp:
    root = shutil.copytree(source, Path(tmp)/'candidate', symlinks=True)
    for name in ('runtime.json','baseline/cryptogenesis/ledger.py','service.py',
                 'web/worker.js','web/core.zip','lib/libcrypto.so.3','extra.py','link'):
        p = root/name
        old = p.read_bytes() if p.exists() else None
        if name == 'link':
            p.symlink_to('runtime.json')
        else:
            p.write_bytes((old or b'') + b'x')
        try:
            inspect(root)
        except ValueError:
            print('refused', name)
        else:
            raise RuntimeError(name)
        p.unlink()
        if old is not None:
            p.write_bytes(old)
    inspect(root)
