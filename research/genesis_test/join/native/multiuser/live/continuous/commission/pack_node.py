"""Package the unmodified private station1 ZIP alongside its optional signer-free page reader."""
import hashlib
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
PIN = 'eec6027551ea68394626b349924be85366d86da32ec4ac0743255648a440163d'


def package(source, target):
    original = source.read_bytes()
    if hashlib.sha256(original).hexdigest() != PIN:
        raise ValueError('Wrong station1 ZIP')
    items = {'station1.zip':original, 'START-HERE.md':(HERE/'NODE.md').read_bytes()}
    for f in sorted((HERE/'segments').glob('**/*')):
        if f.is_file() and (f.suffix in ('.json','.md','.sh','.py') or f.name=='SHA256SUMS'):
            items[f.relative_to(HERE).as_posix()] = f.read_bytes()
    items['SHA256SUMS'] = ''.join(f'{hashlib.sha256(b).hexdigest()}  {k}\n' for k,b in sorted(items.items())).encode()
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_STORED) as z:
        for name, data in sorted(items.items()):
            info = zipfile.ZipInfo(name)
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            z.writestr(info,data)
    print(hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == '__main__':
    package(*map(Path,sys.argv[1:]))
