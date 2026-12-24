"""Uses only a pinned historical archive and an in-memory framed pipe."""
from pathlib import Path
import tempfile, sys
from community_bootstrap import initial, send_floor

class Pipe:
    def __init__(self,run):
        self.run=run
        self.stop=2000
        self.frames=[]
    def guard(self):
        return 1000
    def write(self,data):
        self.frames.append(data)
    def read(self,limit):
        if limit==64 and len(self.frames)>1:
            with tempfile.TemporaryDirectory() as stage:
                info,_=initial(self,self,stage)
                assert info["head"].height==5
        raw=self.frames.pop(0)
        assert len(raw)<=limit
        return raw

p=Pipe("a"*64)
send_floor(p,p,Path(sys.argv[1]))
assert not p.frames
print("H5 pinned stream accepted | sponsor nonce 2 | no signing")
