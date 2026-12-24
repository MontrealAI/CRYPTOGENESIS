"""Offline publication transport, original receipts only. No live checkpoint."""
import sys,time
from pathlib import Path
from community_publication import initial_archive,PublicView,send,encode,parse
from community_public_render import render,sha,pin,MODULES
from recover_h5 import recover,IDS

def check_delivery(path,modules,root):
    profile,rows=recover(path)
    entry,objects,ids=initial_archive(path)
    assert set(IDS.values())<=ids
    feed=encode(dict(schema="node-native-feed-2",entries=[entry]))
    class Buffer:
        def __init__(self):self.frames=[]
        def write(self,b):self.frames.append(b)
        def read(self,n):
            if n==64:view.receive(self)
            b=self.frames.pop(0)
            assert len(b)<=n
            return b
    view=PublicView()
    assert send(Buffer(),feed,objects)
    assert view.snapshot()==(feed,objects)
    floor=dict(chain=profile["chain"],height=5,head=pin(rows[-1][1]),tip=entry["tip"],
               cid=entry["cid"],pin=profile["pin"])
    k=pin({n:sha((modules/n).read_bytes()) for n in MODULES})
    doc,assets=render(root,modules,k,"8.8.8.8","a"*64,floor)
    assert len(assets)==22 and b"PUBLIC TEST" in assets["index.html"] and b"ESSAI PUBLIC" in assets["fr.html"]
    assert b"privateRecipient" not in assets["verify.js"]
    print("PASS | linked native objects",len(objects),"| assets",len(assets),"| historical only")
if __name__=="__main__":check_delivery(*map(Path,sys.argv[1:]))
