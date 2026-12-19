"""Qualify exact TEST bytes against disposable metadata. No signing material leaves this test."""
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_verify import pair,quorum,signed,v


def exercise(candidate,prior,folder):
    now=int(time.time())
    state=folder/'state'
    state.mkdir(mode=0o700)
    roots=[]
    manifest=folder/'manifest'

    def rotate(index,old,new,release):
        file=folder/str(index)
        file.write_bytes(signed(dict(type=v.ROOT,version=index,expires=now+900,
            root=quorum(new),release=quorum(release)),old+new))
        roots.append(file)

    def verify(src,keys,sequence,version,reason=None):
        body=dict(type=v.MANIFEST,version=sequence,expires=now+600,rootVersion=len(roots),
            packageVersion=version,sha256sums=v.digest((src/'SHA256SUMS').read_bytes()))
        manifest.write_bytes(signed(body,keys))
        try:
            assert v.verify(src,roots,manifest,pin,state)==body
        except ValueError as exc:
            if reason is None or reason not in str(exc):
                raise
        else:
            assert reason is None,'Incorrect acceptance'

    first,second,old,current=pair(),pair(),pair(),pair()
    rotate(1,[],first,old)
    pin=v.digest(roots[0].read_bytes())
    verify(candidate,old,1,v.VERSION)
    altered=folder/'altered'
    shutil.copytree(candidate,altered)
    with (altered/v.DEB).open('r+b') as f:
        f.seek(-100,2)
        byte=f.read(1)
        f.seek(-1,1)
        f.write(bytes([byte[0]^1]))
    verify(altered,old,1,v.VERSION,'digest mismatch')
    rotate(2,first,second,current)
    verify(candidate,old,2,v.VERSION,'Signature threshold unmet')
    verify(prior,current,3,'0.2.0~test2','Below minimum')
    verify(candidate,current,4,v.VERSION)
    print('PASS · exact candidate accepted twice with temporary trust, changed byte, revoked signer and previous package rejected')


if __name__=='__main__':
    assert sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.getuid()!=0
    os.umask(0o077)
    with TemporaryDirectory() as folder:
        exercise(Path(sys.argv[1]),Path(sys.argv[2]),Path(folder))
