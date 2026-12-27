"""Only an isolated virtual serial lab. No TCP, file-based key import or signing request."""
import os
from pathlib import Path
import select
import sys
import time
import traceback

sys.path.insert(0, "/lab")

def main():
    os.umask(0o077)
    for _ in range(200):
        ports = {p.read_text().strip(): Path("/dev")/p.parent.name
                 for p in Path("/sys/class/virtio-ports").glob("*/name")}
        if "control" in ports and len(ports)>=3 and all(p.exists() for p in ports.values()):
            break
        time.sleep(0.05)
    assert set(ports) in ({"control","v0","v1"},{"control","v1","v2"},{"control","v0","v1","v2"})
    wire = {name:open(path,"r+b",buffering=0) for name,path in ports.items()}
    os.setgroups([])
    os.setgid(65534)
    os.setuid(65534)
    assert os.geteuid()!=0 and not sys.flags.optimize
    assert set(x.name for x in Path("/sys/class/net").iterdir())=={"lo"}
    import custody as c
    import quorum as q
    import signer as s
    backend=c.crypto.OpenSSLCrypto()
    root=Path("/tmp/worker")
    ctl=wire["control"]

    def send(**kw):
        q.transfer(ctl,kw)

    def receive():
        assert select.select([ctl],[],[],150)[0]
        return q.transfer(ctl)

    send(boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
         lanes=sorted(wire),prior=root.exists(),unix=int(time.time()))
    row=receive()
    key=bytes.fromhex(row["fixture"])
    scope=row["scope"]
    links=[q.Link(i,scope,wire["v"+str(i)],wire["v"+str(i)]) for i in range(3)
           if "v"+str(i) in wire]
    votes=q.Quorum(links)

    def confirm(active,expected):
        state=c.observe(root,key,active)
        assert state["journal"]=={"2":c.REQUEST}
        assert state["generation"]==expected
        if expected>1:
            assert len(state["checkpoint"]["approvals"])==2
            assert all(len(row)==2 for row in state["checkpoint"]["approvals"].values())
        return q.head(q.packet(root))

    if len(links)==2:
        # Two kernels with distinct volatile disks each receive the whole encrypted guard.
        image=row["image"]
        pointer=image["pointer"]
        anchor=pointer["anchor"]
        assert c.fingerprint(anchor["scope"])==scope and anchor["active"]=="source"
        root.mkdir(mode=0o700)
        for label in ("guard","source","backup"):
            (root/label).mkdir(mode=0o700)
        c.wallet.write_json(root/"guard/anchor.json",pointer)
        for label in ("source","backup"):
            c.wallet.write_json(root/label/(anchor["digest"]+".json"),image["body"])
        initial=confirm("source",1)
        send(ready=initial)
        assert receive()=={"go":True}
        try:
            current=s.renew(links,root,key,initial,"source")
        except q.Hold:
            assert confirm("source",1)==initial
            send(result="held")
            assert receive()=={"check_stale":True}
            try:
                s.renew(links,root,key,initial,"source")
            except q.Hold:
                assert confirm("source",1)==initial
                send(stale="held")
            else:
                raise AssertionError("retired worker advanced")
        else:
            assert current==confirm("source",2)
            send(result="committed",head=current)
    else:
        assert not root.exists() and set(row)=={"fixture","scope"}
        # No prior pointer, signed checkpoint or worker image arrives on the control port.
        current=q.head(votes.call("read"))
        successor=s.replace(links,root,key,current,"replacement-1")
        assert successor==confirm("replacement-1",2)
        latest=s.automatic(links,root,key,successor,"replacement-1",2)
        assert latest==confirm("replacement-1",4)
        send(restored=current,head=latest,generation=4)
        assert receive()=={"check_stop":True}
        try:
            s.renew(links,root,key,latest,"replacement-1")
        except q.Hold:
            assert confirm("replacement-1",4)==latest
            send(stop="held")
        else:
            raise AssertionError("STOP ignored")
    receive()

if __name__=="__main__":
    try:
        main()
    except BaseException as exc:
        print("LAB_FAULT",type(exc).__name__,[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
        raise SystemExit(1)
