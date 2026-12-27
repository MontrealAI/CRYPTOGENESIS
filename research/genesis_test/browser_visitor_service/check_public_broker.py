"""Historical delivery must refuse activation at the expired checkpoint."""
from community_broker import Edge,distribute,encode,parse,pin
from community_publication import initial_archive
from pathlib import Path
from community_public_render import MODULES,sha
import sys,time,traceback
from hashlib import sha256

def exercise(path,modules,root):
    entry,objects,ids=initial_archive(path)
    feed=encode(dict(schema="node-native-feed-2",entries=[entry]))
    class Buffer:
        def __init__(self):self.frames=[]
        def write(self,b):self.frames.append(b)
        def read(self,n):
            data=self.frames.pop(0)
            assert len(data)<=n
            return data
    class Source(Buffer):
        def read(self,n):return sha256(self.frames[1]).hexdigest().encode()
    src=Source()
    assert distribute(src,feed,objects)
    dst=Buffer()
    dst.frames=src.frames+[encode(dict(height=5,tip=entry["tip"]))]
    edge=Edge(dst,lambda:True)
    k=pin({n:sha((modules/n).read_bytes()) for n in MODULES})
    chunk=parse(objects[entry["cid"]])
    assert parse(objects[chunk["checkpoints"]])["statement"]["valid_until"]<=time.time()
    try:edge.application(root,modules,k,"8.8.8.8","a"*64,lambda *args:False)
    except ValueError as e:
        assert any(fr.name=="_feed" and "statement" in fr.line for fr in traceback.extract_tb(e.__traceback__))
    else:raise AssertionError("expired H5 accepted")
    assert dst.frames==[sha256(src.frames[1]).hexdigest().encode()]
    print("PASS | H5 delivered and confirmed | application refused expired witness")
if __name__=="__main__":exercise(*map(Path,sys.argv[1:]))
