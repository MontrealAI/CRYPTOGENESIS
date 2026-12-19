"""Source-only unsigned ZIP, from an allowlist. No keys, witness data or state."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

here = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    stage = Path(tmp)/'stage'
    subprocess.run([sys.executable, '-I', '-B', here/'stage.py', here.parents[8], stage], check=True)
    for name in ['rehearse.sh', 'check-window.mjs', 'inputs.json', 'START-HERE.md']:
        (stage/name).write_bytes((here/name).read_bytes())
    inventory = ''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(stage))+'\n'
                        for p in sorted(stage.rglob('*')) if p.is_file())
    (stage/'SHA256SUMS').write_text(inventory)
    with zipfile.ZipFile(sys.argv[1], 'x') as z:
        for p in sorted(stage.rglob('*')):
            if p.is_file():
                entry = zipfile.ZipInfo('TEST-UNSIGNED/'+str(p.relative_to(stage)))
                entry.external_attr = 0o100600 << 16
                z.writestr(entry, p.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
print(hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest(), sys.argv[1])
