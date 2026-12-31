"""Run only as an unprivileged user. No host installation or browser invocation."""
import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from build import NAME, VERSION, HTML, READER, LAUNCHER, build, require, digest, payload


def run(public, package, work):
    require(os.getuid() != 0, 'run unprivileged')
    env = dict(PATH=os.environ['PATH'], LC_ALL='C', HOME=str(work), TMPDIR=str(work))
    def capture(*cmd):
        return subprocess.run(cmd, env=env, cwd=work, check=True, capture_output=True).stdout

    original = digest(package.read_bytes())
    rebuilt = work/'again.deb'
    require(build(public, rebuilt) == original and rebuilt.read_bytes() == package.read_bytes(), 'rebuild')
    second = work/'revision.deb'
    upgrade = '0.1~h15-2'
    build(public, second, upgrade)
    root = work/'test'
    db = root/'var/lib/dpkg'
    for folder in ('updates', 'info', 'triggers'):
        (db/folder).mkdir(parents=True)
    for name in ('status','available'):
        (db/name).touch()
    expected = payload(public)
    mappings = []
    for pkg in (package, second):
        with tarfile.open(fileobj=io.BytesIO(capture('dpkg-deb','--ctrl-tarfile',pkg))) as ctl:
            require(sorted(ctl.getnames())==['.','./control'], 'no maintainer scripts')
        with tarfile.open(fileobj=io.BytesIO(capture('dpkg-deb','--fsys-tarfile',pkg))) as tar:
            files = {}
            for entry in tar:
                require(entry.uid==entry.gid==0 and (entry.isdir() or entry.isfile()), 'archive owners')
                if entry.name=='.': continue
                path=Path(entry.name)
                require(path.parts[:1]==('usr',) and '..' not in path.parts, 'data tree')
                require(entry.mode==(0o755 if entry.isdir() else 0o644), 'mode')
                if pkg==package:
                    mappings.append(f'#{os.getuid()} #{os.getgid()} {entry.mode:o} /{path}\n')
                if entry.isfile(): files[path]=tar.extractfile(entry).read()
            require(files==expected,'exact payload')
    # Map owner/group only in this disposable dpkg database. No change to the Debian archive.
    (db/'statoverride').write_text(''.join(mappings))
    launcher = root/LAUNCHER
    ops = []
    def act(*args):
        capture('dpkg',f'--root={root}',f'--admindir={db}',f'--log={work}/dpkg.log',
                '--force-not-root','--no-triggers',*args)
    def installed(event, pkg, version):
        act('--install',pkg)
        status = capture('dpkg-query',f'--admindir={db}','-W','-f=${Status} ${Version}',NAME).decode()
        require(status=='install ok installed '+version, 'dpkg status')
        for name, raw in expected.items():
            f=root/name
            require(f.is_file() and not f.is_symlink() and f.read_bytes()==raw, 'installed bytes')
        require(digest((root/READER).read_bytes())==HTML,'reader')
        capture('desktop-file-validate',launcher)
        require('Exec=/usr/bin/xdg-open /'+str(READER) in launcher.read_text().splitlines(), 'target')
        ops.append([event,version])
    installed('clean',package,VERSION)
    installed('reinstall',package,VERSION)
    installed('upgrade_metadata_only',second,upgrade)
    installed('rollback_metadata_only',package,VERSION)
    act('--remove',NAME)
    require(all(not (root/name).exists() for name in expected),'uninstall')
    act('--purge',NAME)
    require('Package: '+NAME not in (db/'status').read_text(), 'purge')
    return dict(scope='Local wrapper only. Same public TEST history at both revisions.',
                package_sha256=original,reader_sha256=HTML, installed_files=len(expected),
                build_sha256=digest((here/'build.py').read_bytes()),test_sha256=digest(Path(__file__).read_bytes()),
                dpkg=capture('dpkg','--version').decode().splitlines()[0], operations=ops,
                desktop_entry_valid=True, removed=True, purged=True, private_root=True,
                raw_root_ownership='Unprivileged chown to root failed. Private statoverride maps uid and gid.',
                exact_rebuild=True, archive_owners='root:root', maintainer_scripts=False,
                launcher_executed=False, browser_executed=False, host_install=False, signature=False,
                field_test=False, operational_authority=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('public',type=Path)
    parser.add_argument('package',type=Path)
    args=parser.parse_args()
    with TemporaryDirectory() as tmp:
        print(json.dumps(run(args.public.resolve(),args.package.resolve(),Path(tmp).resolve()),indent=2,sort_keys=True))
