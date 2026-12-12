"""Deterministic allowlisted export. Cold replay one public arm at a time."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from verify import inventory
from common import c, check, encode, sha
FILES = ('launch.json','blocks.jsonl','finish.json')


def export(root,indices,destination):
    with ZipFile(destination,'x') as archive:
        for i in indices:
            path = root/f'arm-{i:05d}'
            result = c.read(path/'pass.json')['result']
            check(inventory(path/'public')==result['receipt'],'public inventory')
            for name in FILES:
                info = ZipInfo(path.name+'/'+name)
                info.compress_type = ZIP_DEFLATED
                with (path/'public'/name).open('rb') as source,archive.open(info,'w') as out:
                    tail = b''
                    while data:=source.read(1024*1024):
                        check(not any(x in tail+data for x in (b'PRIVATE KEY',b'private_pem')),'secret field')
                        tail = data[-64:]
                        out.write(data)
            archive.writestr(ZipInfo(path.name+'/result.json'),encode(result))
    print(sha(destination),destination.name,flush=True)


def verify(path,digest):
    check(sha(path)==digest,'archive mismatch')
    with ZipFile(path) as archive:
        names = archive.namelist()
        arms = sorted(set(s.split('/')[0] for s in names))
        check(arms and names==[arm+'/'+name for arm in arms for name in (*FILES,'result.json')],
              'unexpected or repeated archive member')
        for arm in arms:
            result = c.loads(archive.read(arm+'/result.json'))
            with TemporaryDirectory() as folder:
                root = Path(folder)
                for name in FILES:
                    with archive.open(arm+'/'+name) as src,(root/name).open('xb') as out:
                        shutil.copyfileobj(src,out)
                actual = c.loads(subprocess.check_output([sys.executable,'-I','-B',str(HERE/'verify.py'),
                                 str(root),'--receipt',result['receipt']]))
                check(encode(actual)==encode(result),'replay result mismatch')
                print(arm,actual['active'],actual['height'],actual['receipt'],flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--sha256')
    group.add_argument('--export',type=Path)
    parser.add_argument('--arms',type=int,nargs='+')
    args = parser.parse_args()
    if args.export:
        check(args.arms and sorted(set(args.arms))==args.arms and min(args.arms)>=0,'arm selection')
        export(args.export,args.arms,args.archive)
    else:
        verify(args.archive,args.sha256)

