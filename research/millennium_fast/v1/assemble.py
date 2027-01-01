"""Build edition 1.3 in an empty output directory. Python 3.12+."""
from pathlib import Path
import sys
from hashlib import sha256, file_digest
from zipfile import ZipFile

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'scripts'))
from millennium_fast import ARCHIVE, DETACHED, collection

out = Path.cwd()
if any(out.iterdir()):
    raise SystemExit("Choose an empty directory / Choisissez un dossier vide")
raw, archive, detached = collection(root, lambda r, p: (r / p).read_bytes())
for k, data in {**raw, ARCHIVE: archive, DETACHED: detached}.items():
    path = out / k
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open('xb') as f:
        f.write(data)

with ZipFile(out / ARCHIVE) as z:
    if sorted(z.namelist()) != sorted(raw):
        raise ValueError('Bad ZIP inventory')
    for name, data in raw.items():
        with z.open(name) as f:
            if file_digest(f, 'sha256').digest() != sha256(data).digest():
                raise ValueError(name)
print(sha256(archive).hexdigest(), ARCHIVE, len(archive), len(raw), flush=True)
