"""Boot three local kernels. A single trusted harness holds only new disposable credentials."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import multiprocessing as mp
import os
import select
import shutil
import socket
import subprocess
import sys
import time
import traceback
sys.path.insert(0,"/lab")
import custody as c
import quorum as q

ctx=mp.get_context("spawn")

def reap(p):
    if p.is_alive():
        p.kill()
    p.join(10)
    assert not p.is_alive()

def halt(vm):
    if vm.poll() is None:
        vm.kill()
    vm.wait(timeout=20)

def read(ctl,timeout=100):
    assert select.select([ctl],[],[],timeout)[0]
    return q.transfer(ctl)

def launch(stack,base,i,group,disk=None):
    console=base/("console"+str(i))
    args=["qemu-system-x86_64","-display","none","-no-reboot","-nodefaults","-no-user-config",
          "-machine","pc","-accel","kvm" if os.access("/dev/kvm",os.R_OK|os.W_OK) else "tcg",
          "-cpu","host" if os.access("/dev/kvm",os.R_OK|os.W_OK) else "max",
          "-smp","1","-m","1152M","-kernel","/lab/kernel","-initrd","/lab/ram.gz",
          "-append","console=ttyS0 quiet panic=1 random.trust_cpu=on rdinit=/init",
          "-nic","none","-monitor","none","-serial","file:"+str(console),
          "-object","rng-random,id=r0,filename=/dev/urandom","-device","virtio-rng-pci,rng=r0",
          "-device","virtio-serial-pci,id=serial0"]
    incoming={}
    names=["control"]+["v"+str(i) for i in group]
    if disk is not None:
        names=["control","requests"]
        args[args.index("-append")+1]+=" voter_disk"
        args+=["-drive","id=d,format=raw,cache=writethrough,if=none,file="+str(disk),
               "-device","virtio-blk-pci,drive=d"]
    for name in names:
        path=str(base/(str(i)+name))
        sock=stack.enter_context(socket.socket(socket.AF_UNIX,socket.SOCK_STREAM))
        sock.bind(path)
        sock.listen(1)
        sock.settimeout(35)
        incoming[name]=sock
        args+=["-chardev","socket,id="+name+",path="+path,
               "-device","virtserialport,chardev="+name+",name="+name]
    proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
    stack.callback(halt,proc)
    sockets={k:stack.enter_context(listener.accept()[0]) for k,listener in incoming.items()}
    return proc,sockets.pop("control"),sockets

def exercise(root,stack):
    assert os.geteuid()!=0 and not sys.flags.optimize
    print("QEMU", "KVM" if os.access("/dev/kvm",os.R_OK|os.W_OK) else "TCG",flush=True)
    groups=[(0,1),(1,2),(0,1,2)]
    guests=[launch(stack,root,i,g) for i,g in enumerate(groups)]
    ctls=[g[1] for g in guests]
    boots=[read(sock,150) for sock in ctls]
    unique={x["boot"] for x in boots}
    assert len(unique)==3 and all(len(x)==36 for x in unique)
    for row,group in zip(boots,groups):
        assert not row["prior"] and row["lanes"]==["control"]+["v"+str(i) for i in group]
    print("Three clean kernel boots, separate RAM volumes, AB / BC / ABC",flush=True)
    # Generate all identities only after boot. The deadline and checkpoint use unmodified clocks.
    path=root/"origin"
    path.mkdir(mode=0o700)
    secret=c.AESGCM.generate_key(bit_length=256)
    c.provision(path,secret)
    c.reserve_once(path,secret,"source")
    image=q.packet(path)
    initial=q.head(image)
    scope=c.fingerprint(image["pointer"]["anchor"]["scope"])
    keyset=q.enrolled()
    voters=[q.provision(root/str(i),i,image,keyset) for i in range(3)]
    links=[]
    for seat in voters:
        number=seat.number
        label="v"+str(number)
        channels=[(ports[label],ports[label]) for _,_,ports in guests if label in ports]
        host,service=socket.socketpair()
        stack.callback(host.close)
        links.append(q.Link(number,scope,host,host))
        ready=ctx.Event()
        proc=ctx.Process(target=q.serve,args=(seat,channels+[(service,service)],ready))
        proc.start()
        stack.callback(reap,proc)
        service.close()
        for port,_ in channels:
            port.close()
        assert ready.wait(20)
    votes=q.Quorum(links)
    assert votes.call("read")==image
    transfer=dict(fixture=secret.hex(),scope=scope)
    for ctl in ctls[:2]:
        q.transfer(ctl,dict(transfer,image=image))
    assert [read(ctl) for ctl in ctls[:2]]==[{"ready":initial}]*2
    shutil.rmtree(path)
    del image
    for ctl in ctls[:2]:
        q.transfer(ctl,{"go":True})
    outcomes=[read(ctl) for ctl in ctls[:2]]
    assert sorted(row["result"] for row in outcomes)==["committed","held"]
    winner=next(i for i,o in enumerate(outcomes) if o["result"]=="committed")
    transitioned=outcomes[winner]["head"]
    assert transitioned!=initial
    halt(guests[winner][0])
    assert guests[winner][0].returncode==-9
    assert votes.rejoin()==transitioned
    for pair in (links[:2],links[1:],links[::2]):
        assert q.head(q.Quorum(pair).call("read"))==transitioned
    print("One successor checkpoint. Winning guest destroyed. All voter pairs agree.",flush=True)
    time.sleep(2)
    q.transfer(ctls[2],transfer)
    renewed=read(ctls[2])
    assert renewed["generation"]==4 and renewed["restored"]==transitioned
    assert votes.rejoin()==renewed["head"]
    # Test the other complete copy after authenticated recovery and both timer ticks.
    stale=ctls[1-winner]
    q.transfer(stale,{"check_stale":True})
    assert read(stale)=={"stale":"held"}
    assert q.Quorum(links[:2]).call("stop")
    q.transfer(ctls[2],{"check_stop":True})
    assert read(ctls[2])=={"stop":"held"}
    assert sum((x.directory/"STOP").exists() for x in voters)==2
    print(json.dumps(dict(test_only=True,one_trusted_host=True,physical_independence=False,
          boot_count=len(unique),initial_active_copies=2,committed_copies=1,terminated_accepted_guest=True,
          fresh_worker_recovered_from_voters=True,renewal_count=2,generation=4,stale_held=True,
          unknown_journal_preserved=True,durable_stop_votes=2,stop_held=True,
          public_network=False,settled_transactions=0,operational_authority=False),sort_keys=True))

def main():
    os.umask(0o077)
    with TemporaryDirectory(dir="/tmp") as temp:
        root=Path(temp)
        try:
            with ExitStack() as stack:
                exercise(root,stack)
        except BaseException as exc:
            print("LAB_DRIVER",type(exc).__name__,[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
            for file in sorted(root.glob("console*")):
                for line in file.read_text(errors="replace").splitlines():
                    if line.startswith(("LAB_","insmod:","/init:","/usr/local/bin/python3:")):
                        print(file.name,line[:300])
            raise SystemExit(1)

if __name__=="__main__":
    main()
