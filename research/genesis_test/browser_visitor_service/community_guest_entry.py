"""H5 only. Invoke from measured isolated stock Python inside the seat namespace.
The independent operator connection deposits single-use records outside RPC.
"""
from pathlib import Path
import os,stat,json,re,time
from community_h5_policy import pin,check,validate_head,TIP
from community_public_round import SEATS
from pending_remote import Frames,_claim,private,_canonical

def valid(s):
    return type(s) is str and re.fullmatch("[a-f0-9]{64}",s) is not None

def envelope(run,stop,seat,height,data):
    check(valid(run) and type(stop) is int and time.time()<stop and seat in SEATS)
    check(type(height) is int and height>=5)
    if height==5:
        check(set(data)==set(SEATS) and all(map(valid,data.values())))
    else:
        check(set(data)=={"parent","txid"} and valid(data["txid"]))
        if height==6:check(pin(data["parent"])==TIP)
    return dict(schema="community-00001-public-operator/1",run=run,stop=stop,
                seat=seat,height=height,data=data)

def directory(cfg):
    root=private(Path(cfg["control"]))
    check(root.name==cfg["run"])
    return private(root/"authorizations")

def read(cfg,height):
    path=directory(cfg)/str(height)
    fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        st=os.fstat(fd)
        check(stat.S_ISREG(st.st_mode) and st.st_uid==os.geteuid() and
              stat.S_IMODE(st.st_mode)==0o600 and st.st_nlink==1 and 0<st.st_size<=4096)
        raw=f.read(4097)
    item=envelope(cfg["run"],cfg["stop"],cfg["seat"],height,json.loads(raw)["data"])
    check(raw==_canonical(item)+b"\n")
    return item

def deposit(cfg,cfg_pin,raw,expected):
    check(pin(cfg)==cfg_pin and len(raw)<=4096)
    obj=json.loads(raw)
    height=obj["height"]
    item=envelope(cfg["run"],cfg["stop"],cfg["seat"],height,obj["data"])
    check(pin(item)==expected and raw==_canonical(item))
    _claim(directory(cfg),str(height),item)
    check(read(cfg,height)==item)
    return pin(item)

class Operator:
    def __init__(self,window,write):
        self.window,self.write,self.next=window,write,5

    def distribute(self,height,data):
        check(self.next==height)
        self.next=None
        for seat in SEATS:
            self.window.guard()
            item=envelope(self.window.run,self.window.stop,seat,height,data)
            expected=pin(item)
            check(self.write(seat,_canonical(item),expected)==expected)
        self.window.guard()
        self.next=height+1
        return True

    def barrier(self,run,barrier,reports):
        check(run==self.window.run and valid(barrier))
        return self.distribute(5,reports)

    def phase(self,height,parent,txid):
        check(height>5)
        return self.distribute(height,dict(parent=parent,txid=txid))

def launch(cfg,cfg_pin,protection):
    from community_window import Window
    from community_h5_guest import run_guest
    from recover_h5 import recover
    from qualification.unified_rules import StandardNativeLedger
    from qualification.unified_network import verify_certified
    from cryptogenesis.crypto import OpenSSLCrypto
    check(pin(cfg)==cfg_pin and os.geteuid()==0 and cfg["seat"] in SEATS)
    window=Window(cfg["run"],cfg["stop"],protection)
    root=directory(cfg)
    _claim(root,"started",dict(config=cfg_pin))
    profile,rows=recover(root.parent/"Community-00001-H5-Proof.tgz")
    head=StandardNativeLedger(profile["genesis"],OpenSSLCrypto())
    for seal,cp in rows:
        window.guard()
        head=verify_certified(head,seal)
        stmt=cp["statement"]
        check((head.height,head.tip,head.state_commitment())==
              (stmt["height"],stmt["block_id"],stmt["state_root"]))
    check(head.height==5 and pin(head.tip)==TIP)
    validate_head(head)
    def reports():
        return read(cfg,5)["data"]
    def consume(barrier,seat,report):
        observed=reports()
        check(seat==cfg["seat"] and report==observed[seat]==cfg["report"])
        check(pin(dict(run=window.run,stop=window.stop,tip=head.tip,reports=observed))==barrier)
        _claim(root,"attached",dict(barrier=barrier,report=report))
    def phase(height):
        check(height>5)
        item=read(cfg,height)
        _claim(root,"consumed-"+str(height),dict(record=pin(item)))
        return item["data"]
    frames=Frames(0,1,max_frame=2*head.round_envelope_budget+(8<<20),stop=window.stop)
    run_guest(cfg,cfg_pin,frames,window,head,profile,rows,reports,consume,phase)
