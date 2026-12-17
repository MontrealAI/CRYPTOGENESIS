"""Offline private TEST installer. Authenticate the installer AND ZIP independently first."""
import fcntl
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZipFile

FIELD = '627daa3f11a3ae75af2aee0290417f3e9832984463109d394ce7bfae8c4347a2'


def require(value, message):
    if not value:
        raise ValueError(message)


def install(source, pin, home):
    os.umask(0o077)
    data = source.read_bytes()
    require(sha256(data).hexdigest() == pin, 'ZIP mismatch')
    version = 'field1' if pin == FIELD else 'station1'
    home.mkdir(mode=0o700, exist_ok=True)
    info = home.lstat()
    require(home.is_dir() and not home.is_symlink() and info.st_uid == os.getuid() and
            not info.st_mode & 0o077, 'Private install directory required')
    fd = os.open(home, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        current = home / 'current'
        if current.is_symlink():
            require(os.readlink(current) == 'field1' and version == 'station1', 'No rollback or reinstall')
        else:
            require(not current.exists(), 'Occupied path')
        target = home / version
        require(not target.exists() and not target.is_symlink(), 'Version exists')
        stage = Path(tempfile.mkdtemp(dir=home))
        try:
            with ZipFile(BytesIO(data)) as z:
                names = z.namelist()
                require(len(set(names)) == len(names), 'Duplicate paths')
                expected = {}
                manifests = ['SHA256SUMS', 'FIELD.sha256']
                if version == 'station1':
                    manifests.append('STATION.sha256')
                    require(z.read('STATION.version') == b'station1\n', 'Unsupported package')
                for manifest in manifests:
                    for line in z.read(manifest).decode().splitlines():
                        digest, path = line.split('  ', 1)
                        require(path not in expected, 'Duplicate entry')
                        expected[path] = digest
                require(set(names) == set(expected).union(manifests), 'Incomplete inventory')
                for entry in z.infolist():
                    path = entry.filename
                    require(not path.startswith('/') and not set(path.split('/')) & {'', '.', '..'}
                            and entry.external_attr >> 16 == 0o100644, 'Unexpected path or mode')
                    buf = z.read(entry)
                    require(path in manifests or sha256(buf).hexdigest() == expected[path], 'Manifest mismatch')
                    out = stage / path
                    out.parent.mkdir(parents=True, exist_ok=True)
                    with out.open('xb') as f:
                        f.write(buf)
                        f.flush()
                        os.fsync(f.fileno())
                for root, _, _ in os.walk(stage, topdown=False):
                    directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
                    try:
                        os.fsync(directory)
                    finally:
                        os.close(directory)
            stage.rename(target)
            os.fsync(fd)
            link = home / '.next'
            link.symlink_to(version)
            link.replace(current)
            os.fsync(fd)
        finally:
            if stage.exists():
                shutil.rmtree(stage)
    finally:
        os.close(fd)
    print(version, pin, 'installed, no services started')


if __name__ == '__main__':
    archive, pin, destination = sys.argv[1:]
    install(Path(archive), pin, Path(destination))
