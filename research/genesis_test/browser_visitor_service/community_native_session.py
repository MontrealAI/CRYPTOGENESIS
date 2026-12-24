"""Native Mac subprocess. Receives only prebound descriptors, never provider credentials."""
import json,os,sys,socket,time
from pathlib import Path
from community_active_session import run
from community_h5_policy import pin,check
from community_multiplex import channels
from community_public_guard import NativeReadback
from fresh_h45_link import Stream,Window
from pending_remote import Frames
from guarded_h2_round import SEATS

def main(doc):
    plan=doc["plan"]
    stop=plan["stop"]
    window=Window(stop,lambda:time.time()<stop)
    aws=NativeReadback(doc["sdk"],stop)
    operator=Stream(socket.socket(fileno=doc["deposit"]),window)
    def write(seat,raw,expected):
        check(json.loads(raw)["seat"]==seat)
        operator.write(raw)
        return operator.read(64).decode("ascii")
    def announce(digest,descriptor):
        check(pin(descriptor)==digest)
        with (Path(doc["directory"])/"descriptor.json").open("x") as f:
            json.dump(descriptor,f,sort_keys=True,separators=(",",":"))
            f.flush()
            os.fsync(f.fileno())
        print("DESCRIPTOR",digest,flush=True)
    def seat(n):
        r,w=doc["fds"][n]
        return Frames(r,w,max_frame=64<<20,stop=stop),lambda:(os.close(r),os.close(w))
    r,w=doc["fds"]["edge"]
    with os.fdopen(r,"rb",0) as reader,os.fdopen(w,"wb",0) as writer:
        watch,settlement,publication=channels(reader,writer,stop,lambda:time.time()<stop)
        run(aws=aws,plan=plan,expected=doc["pin"],archive=Path(doc["archive"]),review=Path(doc["review"]),
            directory=Path(doc["directory"]),transports={n:seat(n) for n in SEATS},write=write,
            watch=watch,settlement=settlement,publication=publication,announce=announce,
            client=doc["client"],server=doc["server"])
if __name__=="__main__":main(json.load(sys.stdin))
