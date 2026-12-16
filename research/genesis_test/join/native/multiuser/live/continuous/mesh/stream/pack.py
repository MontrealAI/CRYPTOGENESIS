"""Reproducible unsigned TEST distribution. No generation or signing fixture in the extension."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED
from install_stream import BASE

here = Path(__file__).resolve().parent
kit, dest = map(Path, sys.argv[1:])
members = {k:(here/k).read_bytes() for k in
           ('stream.sh', 'reader.py', 'watch.py', 'install_stream.py', 'START-HERE.md')}
members['station1.zip'] = kit.read_bytes()
if sha256(members['station1.zip']).hexdigest()!=BASE:
    raise ValueError('Station1 mismatch')
members['STREAM.sha256'] = ''.join(sha256(v).hexdigest()+'  '+k+'\n'
                                  for k,v in sorted(members.items())).encode()
with ZipFile(dest, 'x') as z:
    for name, data in sorted(members.items()):
        info = ZipInfo(name)
        info.create_system = 3
        info.external_attr = 0o100644 << 16
        z.writestr(info, data, compress_type=ZIP_STORED if name.endswith('.zip') else ZIP_DEFLATED, compresslevel=6)
print(sha256(dest.read_bytes()).hexdigest(), dest.name)
