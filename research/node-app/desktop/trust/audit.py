"""Offline structural audit of a Linux TEST kit. Never extract or run the package."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile

APP = 'sovereign-node-test-mirror'
PREFIX = 'opt/' + APP + '/'
VERSION = '0.2.0~test3'
DEPENDS = 'libc6 (>= 2.38), libstdc++6, libgcc-s1, libcrypt1, libzstd1, zlib1g, xdg-utils'
# Separate hashes of the exact runtime and npm inventory rows in hosted test2.
# An intentional dependency change requires a reviewed change to these pins.
RUNTIME = '50fac9fc08678b2a3686e34dd2160fc71fd54cf8ad6d8080774e03bbd6cc8c7a'
MODULES = '03716b2c2c6b841b7f9ae3cb07058fcdb0c9ff992b5947785b423f6527156360'
COMPONENTS = '8d19db60da73a6109eedd2d5396862eaa08f6af4e59ebf1da56596f2eb29b471'
DESKTOP = 'usr/share/applications/' + APP + '.desktop'
ICON = 'usr/share/icons/hicolor/scalable/apps/' + APP + '.svg'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def revision(version):
    match = isinstance(version, str) and re.fullmatch(r'0\.2\.0~test([1-9][0-9]{0,8})', version)
    require(match, 'Unsupported TEST package version')
    return int(match[1])


def package_name(version):
    revision(version)
    return f'{APP}_{version}_amd64_UNSIGNED.deb'


@contextlib.contextmanager
def regular(path, limit):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), 'rb') as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit, 'Unexpected file')
        yield f


def read(path, limit):
    with regular(path, limit) as f:
        data = f.read(limit + 1)
        require(len(data) <= limit, 'Oversized input')
        return data


@contextlib.contextmanager
def archive(deb, flag):
    # Read both tar streams from the same descriptor used for the digest.
    deb.seek(0)
    with subprocess.Popen(['/usr/bin/dpkg-deb', flag, '-'], stdin=deb, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, env={'PATH':'/usr/bin:/bin','LC_ALL':'C'}) as proc:
        try:
            with tarfile.open(fileobj=proc.stdout, mode='r|', bufsize=1 << 20) as tar:
                yield tar
            # dpkg emits padded tar streams.
            padding = proc.stdout.read(1 << 20)
            require(len(padding) < 1 << 20 and not any(padding), 'Unexpected archive trailer')
            require(proc.wait() == 0, 'Invalid Debian archive')
        finally:
            if proc.poll() is None:
                proc.kill()


def control(deb, version):
    with archive(deb, '--ctrl-tarfile') as tar:
        files = []
        for entry in tar:
            require(entry.uid == entry.gid == 0, 'Invalid control ownership')
            if entry.isdir() and entry.name == '.':
                continue
            require(entry.name == './control' and entry.isreg() and entry.size <= 16384
                    and not files, 'Unexpected control member or maintainer script')
            files.append(tar.extractfile(entry).read().decode('utf8'))
    require(len(files) == 1, 'Missing control')
    fields = {}
    for line in files[0].splitlines():
        if line.startswith(' ') and list(fields)[-1:] == ['Description']:
            continue
        field, sep, value = line.partition(': ')
        require(sep and field not in fields, 'Unexpected or duplicate control field')
        fields[field] = value
    require(set(fields) == {'Package','Version','Architecture','Section','Priority','Maintainer',
                            'Installed-Size','Depends','Description'}
            and fields['Package'] == APP and fields['Version'] == version
            and fields['Architecture'] == 'amd64', 'Wrong package, version or architecture')
    require(fields['Depends'] == DEPENDS, 'Unexpected system dependencies')


def contents(deb, files, bom, version):
    sbom = json.loads(bom)
    require(isinstance(sbom, dict) and sbom.get('bomFormat') == 'CycloneDX'
            and sbom.get('metadata') == {'component':{'name':APP,'version':version,'type':'application'}}
            and digest(canonical(sbom.get('components'))) == COMPONENTS, 'SBOM mismatch')
    expected, runtime, modules = {}, hashlib.sha256(), hashlib.sha256()
    for line in files.splitlines(keepends=True):
        require(re.fullmatch(rb'[0-9a-f]{64}  [^\r\n]+\n', line), 'Malformed file inventory')
        path = line[66:-1].decode('utf8')
        require(path not in expected and (path.startswith(PREFIX) or path in (DESKTOP, ICON))
                and not path.endswith(('.pem','.key','.crt','.p12','.journal','.sqlite','.log','.bak'))
                and Path(path).as_posix() == path and '..' not in Path(path).parts
                and all(ord(c) >= 32 and c != chr(92) for c in path),
                'Unexpected or duplicate path')
        if path.startswith((PREFIX+'bin/', PREFIX+'lib/', PREFIX+'licenses/')):
            runtime.update(line)
        if path.startswith(PREFIX+'app/engine/node_modules/'):
            modules.update(line)
        expected[path] = line[:64].decode()
    require(runtime.hexdigest() == RUNTIME and modules.hexdigest() == MODULES,
            'Runtime or npm bytes differ from the hosted pins')
    require({PREFIX+'run',PREFIX+'app/launch.py',DESKTOP,ICON} <= expected.keys(),
            'Missing desktop entry point')
    for name, data in [('FILES.sha256',files),('mirror.cdx.json',bom)]:
        require(PREFIX+name not in expected, 'Self-referential inventory')
        expected[PREFIX+name] = digest(data)
    directories = {str(d) for name in expected for d in Path(name).parents}
    size, count = 0, len(expected)-2
    with archive(deb, '--fsys-tarfile') as tar:
        for item in tar:
            name = item.name.removeprefix('./')
            require(item.uid == item.gid == 0, 'Invalid payload ownership')
            if item.isdir():
                require(name in directories and item.mode == 0o755, 'Unexpected directory')
                directories.remove(name)
                continue
            mode = 0o755 if name == PREFIX+'run' or name.startswith(PREFIX+'bin/') else 0o644
            size += item.size
            require(item.isreg() and item.mode == mode and name in expected
                    and size <= 768 << 20, 'Unexpected package member or permissions')
            require(hashlib.file_digest(tar.extractfile(item),'sha256').hexdigest() == expected.pop(name),
                    'Payload mismatch')
    require(not expected and not directories, 'Incomplete package')
    return count


def inventory(directory, expected, version=VERSION):
    name = package_name(version)
    require(not directory.is_symlink() and {p.name for p in directory.iterdir()} ==
            {'FILES.sha256','mirror.cdx.json',name,'SHA256SUMS'}, 'Unexpected inventory members')
    sums = read(directory/'SHA256SUMS', 4096)
    require(digest(sums) == expected, 'Manifest does not match SHA256SUMS')
    files = read(directory/'FILES.sha256',16 << 20)
    bom = read(directory/'mirror.cdx.json',4 << 20)
    with regular(directory/name,512 << 20) as deb:
        sha = hashlib.file_digest(deb,'sha256').hexdigest()
        actual = f'{digest(files)}  FILES.sha256\n{digest(bom)}  mirror.cdx.json\n{sha}  {name}\n'
        require(actual.encode() == sums, 'Inventory format or file digest mismatch')
        control(deb, version)
        count = contents(deb, files, bom, version)
    return count, sha


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', default=VERSION, help='Historical inspection only, no rollback floor update')
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    count, sha = inventory(args.directory,digest(read(args.directory/'SHA256SUMS',4096)),args.version)
    print(f'{APP} {args.version} amd64 · {count} files + 2 inventory files · SHA-256 {sha}')
    print('Structural check only. No publisher authentication or installation.')
