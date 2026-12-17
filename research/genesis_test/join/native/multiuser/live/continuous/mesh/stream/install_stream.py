"""Install the independently authenticated TEST archive in a private directory."""
from hashlib import sha256
import fcntl
import os
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

BASE = 'eec6027551ea68394626b349924be85366d86da32ec4ac0743255648a440163d'


def require(ok):
    if not ok:
        raise ValueError('Installation refused')


def check(directory, manifest):
    for line in (directory/manifest).read_text().splitlines():
        digest, name = line.split('  ', 1)
        p = directory/name
        require(p.is_file() and not p.is_symlink() and sha256(p.read_bytes()).hexdigest()==digest)


def main(home):
    root = Path(__file__).resolve().parent
    os.umask(0o077)
    check(root, 'STREAM.sha256')
    archive = root/'station1.zip'
    require(sha256(archive.read_bytes()).hexdigest()==BASE)
    home.mkdir(mode=0o700, exist_ok=True)
    info = home.lstat()
    require(home.is_dir() and not home.is_symlink() and info.st_uid==os.getuid() and not info.st_mode&0o077)
    fd = os.open(home, os.O_DIRECTORY | os.O_NOFOLLOW)
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    current = home/'current'
    require((not current.exists() and not current.is_symlink()) or
            (current.is_symlink() and os.readlink(current)=='station1'))
    base = home/'station1'
    require(not base.is_symlink() and not (home/'stream2').exists())
    with ZipFile(archive) as z:
        if not base.exists():
            stage = Path(tempfile.mkdtemp(dir=home))
            z.extractall(stage)
            stage.rename(base)
        require(sorted(z.namelist())==sorted(str(p.relative_to(base)) for p in base.rglob('*') if p.is_file()))
        for name in z.namelist():
            path = base/name
            require(not path.is_symlink() and path.resolve().is_relative_to(base.resolve()) and path.read_bytes()==z.read(name))
    stage = Path(tempfile.mkdtemp(dir=home))
    for name in ('stream.sh','reader.py','watch.py','START-HERE.md'):
        (stage/name).write_bytes((root/name).read_bytes())
    stage.rename(home/'stream2')
    switch = home/'.current-stream'
    switch.symlink_to('stream2')
    switch.replace(current)
    os.fsync(fd)
    os.close(fd)
    print('Installed stream2. Original station1 in station1/. Services stopped.')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
