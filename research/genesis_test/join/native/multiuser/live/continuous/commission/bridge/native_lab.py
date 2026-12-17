"""Disposable native TEST seats for the packaged participant gateway. No restart or key export."""
import json
import os
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
LIVE=HERE.parents[2]
sys.path[:0]=list(map(str,(LIVE,LIVE/'restart',LIVE/'continuous',LIVE.parents[5],LIVE.parents[1]/'web')))
from exercise import raw, sha, cid
from exchange import Exchange
from service import write, require, validate_renewal
from intake import match, request_id
import port

PINS={'field.py':'cd7377e52143626a5f16452325b60408c4b0977a530983fb015831fe5f54aaef',
      'fixture.py':'28a15a1eacd445f20e6d52fabd87687a64ee072252372eb079dbcd50888cfaf4',
      'fixture_recovery.py':'e5b154c53e8837d2bda187d0f9bdcf733d6665983d3ec6c90adca8729e161d93'}


class Room:
    def __init__(self, kit, folder, spool):
        self.folder=folder
        self.ex=Exchange(spool,folder,write)
        # Local, digest-pinned TEST role implementations from the shipped browser kit.
        api=vars(port)
        for name,pin in PINS.items():
            buf=(kit/name).read_bytes()
            require(sha(buf)==pin,'Wrong fixture source')
            exec(compile(buf,name,'exec'),api)
        self.call=api['dispatch']
        roster=[port.Seat(n) for n in port.SEATS]
        self.seats=roster[:3]
        parties={n:self.call(n,'party',n) for n in ('sponsor','alice','bob','recipient')}
        self.doc=self.call('gov','council',{s.identity:port.policy(s.keys) for s in roster},parties)
        self.call('sponsor','install',self.doc)
        self.delta={}
        self.m=dict(schema='join-native-history-1',profile=self.put(
            {k:self.doc[k] for k in ('chain','genesis','policy','pin')}),seals=[],receipts=[],checkpoints=[])
        self.doc['receipts']=[]
        for s in self.seats:
            require(s.bind(self.doc)==self.doc['chain'],'Wrong TEST binding')
        self.settle(self.call('gov','stage','compute',dict(scope='temporary-test',state=self.call('gov','status'))))

    def put(self,obj):
        data=raw(obj)
        key=cid(data)
        self.delta[key]=data.decode()
        return key

    def settle(self,item):
        for seat in self.seats:
            seat.start(item)
        time.sleep(.83)
        frames=[]
        for _ in range(160):
            votes=[s.step([v for j,v in enumerate(frames) if j!=i]) for i,s in enumerate(self.seats)]
            seal=next((v['seal'] for v in votes if v['seal']),None)
            if seal:
                break
            frames=[v['frame'] for v in votes]
            time.sleep(.16)
        require(seal and sorted(seal['native_block']['certificate'])==['seat-a','seat-b','seat-c'],'Quorum')
        cp=self.call('gov','advance',seal)
        tip=cp['statement']['block_id']
        require(all(s.finish(seal)==tip for s in self.seats),'Divergent signer')
        require(self.call('sponsor','receive',seal)==tip,'Divergent sponsor')
        packet=self.call('gov','publish',seal,cp)
        require(packet['ids']==[port.transaction_id(item)],'Intent mismatch')
        for k,obj in (('seals',seal),('receipts',packet['receipts']),('checkpoints',cp)):
            self.doc[k].append(obj)
            self.m[k].append(self.put(obj))
        root=self.put(self.m)
        h=len(self.doc['seals'])
        if h==1:
            self.pins=dict(head=packet['head'],tip=tip,chain=self.doc['chain'],pin=self.doc['pin'],height=1,cid=root)
        self.saved=dict(doc=self.doc,root=root,pins=self.pins,manifest=self.m)
        if h==1:
            write(self.folder/'reader.json',raw(dict(root=root,pins=self.pins,blocks=self.delta)))
            self.ex.certified(self.saved)
        else:
            self.ex.append(self.saved,self.delta)
        self.delta={}
        self.tip=tip
        self.anchor=port.history.retained_anchor(cp['statement'])
        self.renew()
        print('CERTIFIED',h,root,packet['ids'][0],flush=True)

    def renew(self):
        require(all(s.ledger.tip==self.tip for s in self.seats),'Inactive quorum')
        self.bundle=self.call('gov','renew_confirmed_tip',self.tip)
        self.anchor=validate_renewal(self.saved,self.bundle,self.anchor,int(time.time()))
        self.ex.ready(self.saved,self.bundle)

    def offer(self):
        path=self.folder/'inbox'
        data=path.read_bytes()
        req=json.loads(data)
        key=request_id(req['key'],req['item'])
        require(key==req['id'] and raw(req)==data,'Bad request')
        result=match(self.doc,key)
        if result is None:
            tx=self.call('sponsor','admission',req['key'],req['item'])
            if tx:
                self.ex.respond(raw(dict(id=key,status='pending',tx=port.transaction_id(tx))))
                self.settle(tx)
                result=match(self.doc,key)
                require(result and result['tx']==port.transaction_id(tx),'Outcome mismatch')
            else:
                result=dict(status='refused')
        self.ex.respond(raw(dict(id=key,**result)))
        path.unlink()
        self.ex.inbox.unlink()

    def run(self):
        try:
            beat=0
            while True:
                if self.ex.take():
                    self.offer()
                if (self.folder.parent/'stop').exists():
                    require(not self.ex.inbox.exists(),'Undrained')
                    break
                if time.monotonic()-beat>2:
                    require(all(s.ledger.tip==self.tip for s in self.seats),'Quorum lost')
                    if time.time()-self.anchor['issued_at']>=1200:
                        self.renew()
                    self.ex.ready(self.saved,self.bundle)
                    beat=time.monotonic()
                time.sleep(.1)
        finally:
            self.ex.close()


if __name__=='__main__':
    os.umask(0o077)
    kit,lab=map(Path,sys.argv[1:])
    sys.path.append(str(kit.parent/"lib"))
    require(__debug__ and os.geteuid()!=0 and lab.resolve()==lab and (lab/'fresh-test-only').is_file()
            and not any((lab/'spool/out').iterdir()) and not any((lab/'spool/in').iterdir()),'Fresh TEST lab only')
    folder=lab/'native'
    folder.mkdir(mode=0o700)
    os.chdir(folder)
    Room(kit,folder,lab/'spool').run()
