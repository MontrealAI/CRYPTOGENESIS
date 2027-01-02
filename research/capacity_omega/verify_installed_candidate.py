"""Authenticate every wheel package member and its installed bytes against a pinned Git tree."""
from pathlib import Path, PurePosixPath
from hashlib import sha256
import argparse,json,subprocess,sysconfig,zipfile


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wheel',type=Path)
    parser.add_argument('--source',required=True)
    args=parser.parse_args()
    git=lambda *a:subprocess.check_output(['git','--no-replace-objects',*a])
    check(git('rev-parse','HEAD').decode().strip()==args.source,'wrong checked-out source')
    check(not git('status','--porcelain','--untracked-files=no'),'dirty tracked source')
    installed=Path(sysconfig.get_path('purelib')).resolve()
    names=set(); hashes={}
    with zipfile.ZipFile(args.wheel) as wheel:
        for item in wheel.infolist():
            name=item.filename
            if not name.startswith(('cryptogenesis/','qualification/','sovereign_compute/')) or item.is_dir():
                continue
            path=PurePosixPath(name)
            check(not path.is_absolute() and '..' not in path.parts and name not in names,'invalid or duplicate package member')
            names.add(name)
            src='distribution/cryptogenesis/__init__.py' if name=='cryptogenesis/__init__.py' else name
            data=wheel.read(item)
            check(git('show',args.source+':'+src)==data,'wheel member differs from pinned source: '+name)
            target=installed.joinpath(*path.parts)
            check(not target.is_symlink() and target.resolve().is_relative_to(installed) and target.read_bytes()==data,
                  'installed member differs from wheel: '+name)
            hashes[name]=sha256(data).hexdigest()
    check({'cryptogenesis/ledger.py','sovereign_compute/capacity_v6_execution.py',
           'sovereign_compute/capacity_v7_renewal.py','qualification/native_history.py'}<=names,'required native package member missing')
    print(json.dumps({'source':args.source,'wheel_sha256':sha256(args.wheel.read_bytes()).hexdigest(),
                      'matched_members':len(names),'package_files':hashes},sort_keys=True,indent=2))


if __name__=='__main__':
    main()
