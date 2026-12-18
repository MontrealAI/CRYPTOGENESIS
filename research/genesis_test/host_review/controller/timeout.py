"""Timeout trial with three fixed voters. Process mode only tests the controller.

Use this source with cold_boot/guest.py. The archived process replay and its
inputs.json retain their original controller bytes at db16f427.
"""
import hashlib,json,os,subprocess,sys,time,tempfile,shutil,uuid,signal
from pathlib import Path
from contextlib import ExitStack
kit,work,out=map(lambda x:Path(x).resolve(),sys.argv[1:4])
vm=sys.argv[4]=='guest'
if not vm and sys.argv[4]!='process': raise ValueError('mode')
out.mkdir()
os.umask(0o077)
signal.alarm(1400)
def check(ok,label):
    if not ok: raise ValueError(label)
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def save(name,data):
    (out/(name+'.json')).write_text(json.dumps(data,sort_keys=True,separators=(',',':')))
pin=sha(kit/'runtime.json')
sys.path.insert(0,str(kit/'baseline'))
os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO']=str(kit/'lib/libcrypto.so.3')
os.environ['CRYPTOGENESIS_LIBSODIUM']=str(kit/'lib/libsodium.so.23')
ns={'__name__':'native_adapter'}
for n in ['port.py','field.py']:
    path=kit/'web'/n
    exec(compile(path.read_bytes(),str(path),'exec'),ns)
Operator,commission,digest,Reader,grant,replay=[ns[n] for n in ('Operator','commission','digest','Reader','grant','replay')]
class Guest:
    def __init__(self,name):
        self.name=name
        self.disk=work/(name+'.raw')
        self.records=[]
        if vm:
            with self.disk.open('xb') as f: f.truncate(256<<20)
            subprocess.run(['mkfs.ext4','-q','-F',self.disk],check=True)
        else:
            self.disk.mkdir(mode=0o700)
    def write(self,msg):
        self.p.stdin.write(msg+b'\n')
        self.p.stdin.flush()
    def start(self,binding):
        if vm:
            accel='kvm' if os.access('/dev/kvm',os.R_OK|os.W_OK) else 'tcg'
            cmd=['qemu-system-x86_64','-accel',accel,'-cpu','host' if accel=='kvm' else 'max',
                 '-nodefaults','-display','none','-monitor','none','-nic','none','-no-reboot','-m','768',
                 '-serial','file:'+str(work/(self.name+'-'+str(len(self.records))+'.console')),
                 '-kernel',str(work/'kernel'),'-initrd',str(work/'initrd.gz'),
                 '-append','console=ttyS0 panic=1 rdinit=/init',
                 '-drive','file='+str(self.disk)+',if=virtio,format=raw,cache=writeback',
                 '-device','virtio-rng-pci','-device','virtio-serial-pci',
                 '-chardev','stdio,id=wire,signal=off','-device','virtserialport,chardev=wire,name=review']
            cwd=work
        else:
            cmd=[sys.executable,'-ISB',kit/'service.py',pin,self.name,binding]
            cwd=self.disk
        self.p=subprocess.Popen(cmd,cwd=cwd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            env={'HOME':str(cwd),'PATH':'/usr/bin:/bin'})
        stack.callback(self.cleanup,self.p)
        if vm:
            record=json.loads(self.p.stdout.readline())
            # guest.py checks the ext4 mount and sends the 16 UUID bytes as hex.
            volume=record.get('volume')
            check(record.get('runtime')==pin and isinstance(volume,str) and
                  len(volume)==32 and all(c in '0123456789abcdef' for c in volume),'guest disk')
            uuid.UUID(record['boot'])
            if self.records:
                check(record['volume']==self.records[0]['volume'],'changed disk')
                check(record['boot'] not in [r['boot'] for r in self.records],'kernel did not reboot')
            self.write(json.dumps([self.name,pin,binding]).encode())
        else: record={'mode':'process'}
        self.records.append(record)
    @staticmethod
    def cleanup(p):
        if p.poll() is None:
            p.kill()
            p.wait()
    def stop(self):
        if vm:
            self.write(b'REBOOT')
            check(self.p.stdout.readline().strip()==b'OFFLINE','disk unmount')
        self.p.stdin.close()
        check(self.p.wait(timeout=45)==0,'guest exit')
    def __call__(self,*args):
        self.write(json.dumps(args).encode())
        return json.loads(self.p.stdout.readline())
def measure(stage):
    data={n:v('measure') for n,v in seats.items()}
    for n,r in data.items():
        check(r['runtime']==pin and r['identity']==digest(roster[n]) and r['profile']==digest(cfg)
              and r['seat']==n and r['height']==len(d['seals']),'seat measurement')
        if d['checkpoints']:
            s=d['checkpoints'][-1]['statement']
            check((r['tip'],r['state'])==(s['block_id'],s['state_root']),'state')
    save(stage,data)
    return data
def reboot(stage):
    for v in seats.values(): v.stop()
    for n,v in seats.items():
        v.start(bindings[n])
        v('restore',roster,d['checkpoints'][-1])
    print('recovered',stage,flush=True)
    return measure(stage)
def certify(item,interrupt=False):
    active=list(seats.values())[:3]
    for v in active: check(v('admit',item).get('accepted'),'rejected intent')
    if interrupt:
        data=reboot('pending')
        for v in active: check(data[v.name]['pending']==[digest(item)],'lost queue')
    time.sleep(.8)
    frames=[]
    for _ in range(500):
        results=[v('poll',[x for j,x in enumerate(frames) if j!=i]) for i,v in enumerate(active)]
        frames=[r['frame'] for r in results]
        seal=next((r['seal'] for r in results if r['seal']),None)
        if seal: break
        time.sleep(.1)
    check(seal,'quorum')
    w=roles['witness-1'].attest(seal)
    proofs=[w,roles['witness-2'].attest(seal,w)]
    # Match drive.py's guest delivery delay for the whole-second QEMU clock.
    if vm: time.sleep(2)
    rows=[v('accept',seal,proofs) for v in seats.values()]+[v.accept(seal,proofs) for v in roles.values()]
    r=rows[0]
    check(all(x==r for x in rows) and r['ids']==[digest(item)],'conflicting results')
    d['seals'].append(seal)
    d['checkpoints'].append(r['checkpoint'])
    d['receipts'].append(r['receipts'])
    print('native height',r['height'],flush=True)
    return dict(chain=d['chain'],pin=d['pin'],**{k:r[k] for k in ('height','head','tip')})
with ExitStack() as stack:
    seats={n:Guest(n) for n in ns['SEATS']}
    roles={n:Operator(n) for n in [*ns['WITNESSES'],'sponsor']}
    for v in seats.values(): v.start('new')
    roster={n:v('enroll_role',n) for n,v in seats.items()}|{n:v.public for n,v in roles.items()}
    cfg=commission(roster)
    bindings={n:digest(dict(runtime=pin,seat=n,profile=digest(cfg),identity=digest(roster[n]))) for n in seats}
    for v in seats.values(): check(v('bind_roster',roster,digest(cfg))==cfg,'commission')
    for role in roles.values(): role.bind_roster(roster,digest(cfg))
    d=dict(cfg,seals=[],checkpoints=[],receipts=[])
    measure('before')
    first=certify(roles['sponsor'].permit())
    client=Reader(d,first)
    request=grant(client)
    funded=certify(roles['sponsor'].permit(request))
    def payment(head,amount):
        sender=Reader(d,head)
        sender.keys=client.keys
        sender.owner=client.owner
        return sender.send('recipient',amount)
    tx=payment(funded,7)
    paid=certify(tx,True)
    measure('paid')
    reboot('settled')
    next_tx=payment(paid,5)
    final=certify(next_tx)
    end=measure('final')
    for v in seats.values(): v.stop()
    for r in end.values(): check(not r['pending'],'queue')
    boots={n:v.records for n,v in seats.items()}
    if vm:
        check(len({r['boot'] for rows in boots.values() for r in rows})==12,'boot IDs')
        check(len({rows[0]['volume'] for rows in boots.values()})==4,'disk identities')
    result=replay(d)
    rows=result['rows']
    check(len(rows)==4 and result['tip']==final['tip'],'replay')
    check([r['ids'] for r in rows[2:]]==[[digest(tx)],[digest(next_tx)]],'inclusion')
    for r,b,to,fee in zip(rows[1:],[100,84,70],[2,9,14],[23,32,41],strict=True):
        a=r['accounts']
        check([a[client.owner][0],a['recipient'][0],a['fees'][0]]==[b,to,fee] and sum(v[0] for v in a.values())==10000,'conservation')
    save('history',d)
    save('replay',result)
    save('boots',boots)
    save('summary',dict(mode=sys.argv[4],runtime=pin,bindings=bindings,chain=cfg['chain'],tip=result['tip'],
        pending=digest(tx),fresh=digest(next_tx),final=70,recipient=14,fees=41,total=10000))
    shutil.copyfile(kit/'runtime.json',out/'runtime.json')
    print('PASS',sys.argv[4],flush=True)
