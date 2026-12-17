"""Offline packaging review. Fixed non-routable authority. Writes only a new ZIP."""
from pathlib import Path
import sys,hashlib,tempfile,zipfile,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reader_trial import bundle,materialize


def stage(archive,assets,target):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        keys=materialize(archive,root,root/'pins')
        files=bundle(assets,root,root/'pins',keys,'https://observer.invalid')
    files['SHA256SUMS']=''.join(hashlib.sha256(data).hexdigest()+'  '+name+'\n'
                               for name,data in sorted(files.items())).encode()
    with zipfile.ZipFile(target,'x') as z:
        for name,data in sorted(files.items()):
            info=zipfile.ZipInfo('history/'+name)
            info.external_attr=0o100644<<16
            z.writestr(info,data)
    with zipfile.ZipFile(target) as z:
        assert len(z.namelist())==len(files)
        for k,v in files.items():assert z.read('history/'+k)==v
    print(len(files),target.stat().st_size,hashlib.sha256(target.read_bytes()).hexdigest())


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    stage(*map(Path,sys.argv[1:]))
