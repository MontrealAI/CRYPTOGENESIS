"""Run only after the entire ZIP has been authenticated out of band."""
from hashlib import file_digest
import os
from pathlib import Path
import sys
from zipfile import ZipFile

def verify(ok):
    if not ok:
        raise ValueError('Unexpected NODE installation / Installation inattendue')

def check(base, rows, exclude=()):
    actual=set()
    for parent,dirs,files in os.walk(base):
        for name in dirs[:]:
            p=Path(parent)/name
            verify(not p.is_symlink())
            if str(p.relative_to(base)) in exclude:
                dirs.remove(name)
        for name in files:
            p=Path(parent)/name
            k=p.relative_to(base).as_posix()
            if k in exclude:
                continue
            verify(not p.is_symlink() and p.is_file() and k in rows)
            with p.open('rb') as f:
                verify(file_digest(f,'sha256').hexdigest()==rows[k])
            actual.add(k)
    verify(set(rows)==actual)

if __name__=='__main__':
    from hashlib import sha256
    verify(sys.version_info[:3]==(3,12,16))
    root=Path(__file__).resolve().parent
    index=root/'MIRROR.sha256'
    verify(index.is_file() and not index.is_symlink())
    entries=[s.split('  ',1) for s in index.read_text().splitlines()]
    table={k:h for h,k in entries}
    verify(len(entries)==len(table))
    check(root,table,('native','MIRROR.sha256'))
    native=root/'native'
    verify(not native.is_symlink())
    if native.exists():
        verify((native/'current').is_symlink() and os.readlink(native/'current')=='stream2')
        with ZipFile(root/'beacon/stream/station1.zip') as z:
            verify((native/'station1').is_dir() and not (native/'station1').is_symlink())
            check(native/'station1',{k:sha256(z.read(k)).hexdigest() for k in z.namelist()})
        verify(not (native/'stream2').is_symlink())
        check(native/'stream2',{k:table['beacon/stream/'+k] for k in
              ('stream.sh','reader.py','watch.py','START-HERE.md')})
