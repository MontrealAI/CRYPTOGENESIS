"""Export only the public archive of a completed local test_hybrid.py exercise."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile,ZipInfo
from replay_hybrid import FILES
import sys

root,dest=map(Path,sys.argv[1:])
copies={'payment-h4.jsonl':'portable/early/proof.jsonl','payment-h7.jsonl':'portable/later/proof.jsonl'}
with ZipFile(dest,'x') as z:
    for name in sorted(FILES):
        entry=ZipInfo(name)
        entry.create_system=3
        entry.external_attr=0o100600<<16
        z.writestr(entry,(root/copies.get(name,name)).read_bytes())
print(sha256(dest.read_bytes()).hexdigest(),dest.name)
