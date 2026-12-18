"""Four offline Linux machines. The optional process mode is only a controller regression."""
import hashlib,json,os,subprocess,sys,time,tempfile,shutil,uuid,signal
from pathlib import Path
from contextlib import ExitStack
root=Path(__file__).resolve().parent
mode=sys.argv[1]
if mode not in ('prepare','resume','control-start','control-finish'): raise ValueError('invalid stage')
control=mode.startswith('control')
start=mode in ('prepare','control-start')
work=Path(sys.argv[2]).absolute()
if work.is_symlink() or work.resolve().is_relative_to(root) or os.geteuid()==0: raise ValueError('use separate non-root storage')
kit=work/'kit'
out=work/'public'
vm=False
os.umask(0o077)
if start:
    work.mkdir(mode=0o700)
    out.mkdir()
if work.stat().st_mode&0o077 or work.stat().st_uid!=os.getuid(): raise ValueError('private storage required')
if not control:
    fstype=subprocess.check_output(['stat','-f','-c','%T',work],text=True).strip()
    if fstype not in ('ext2/ext3','xfs','btrfs','zfs'): raise ValueError('require durable storage')
if start:
    shutil.copytree(root/'kit',kit)
    subprocess.run([sys.executable,'-ISB',kit/'guard.py'],check=True,stdout=subprocess.DEVNULL)
def inventory():
    h=hashlib.sha256()
    for p in sorted(work.rglob('*')):
        if p.is_symlink(): raise ValueError('link in state')
        if p.is_file():
            h.update(str(p.relative_to(work)).encode()+bytes([0])+hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()
def identifier(salt,filename):
    b=Path(filename).read_bytes().strip()
    if not b: raise ValueError('identity unavailable')
    return hashlib.sha256(salt.encode()+b).hexdigest()
def record(salt):
    return dict(machine=identifier(salt,'/etc/machine-id'),boot=identifier(salt,'/proc/sys/kernel/random/boot_id'),
        python=hashlib.sha256(Path('/proc/self/exe').read_bytes()).hexdigest())
if not start:
    if inventory()!=sys.argv[3]: raise ValueError('state inventory changed')
    saved=json.loads((work/'handoff.json').read_bytes())
    now=record(saved['salt'])
    old=saved['machine']
    if control!=saved['control'] or now['machine']!=old['machine'] or now['python']!=old['python']: raise ValueError('different host or build')
    if not control and now['boot']==old['boot']: raise ValueError('unchanged kernel boot')
    if control and now['boot']!=old['boot']: raise ValueError('control requires same boot')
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
        if start: self.disk.mkdir(mode=0o700)
    def write(self,msg):
        self.p.stdin.write(msg+b'\n')
        self.p.stdin.flush()
    def start(self,binding):
        cmd=[sys.executable,'-ISB',kit/'service.py',pin,self.name,binding]
        cwd=self.disk
        self.p=subprocess.Popen(cmd,cwd=cwd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            env={'HOME':str(cwd),'PATH':'/usr/bin:/bin'})
        stack.callback(self.cleanup,self.p)
        self.records.append({'mode':'process'})
    @staticmethod
    def cleanup(p):
        if p.poll() is None:
            p.kill()
            p.wait()
    def stop(self):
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
    active=list(seats.values())[1:] if len(d['seals'])==3 else list(seats.values())[:3]
    if not interrupt:
        for v in active: check(v('admit',item).get('accepted'),'rejected intent')
    if interrupt:
        data=measure('pending')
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
    def payment(head,amount):
        sender=Reader(d,head)
        sender.keys=client.keys
        sender.owner=client.owner
        return sender.send('recipient',amount)
    wallet=ns['wallet']
    if start:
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
        tx=payment(funded,7)
        for v in list(seats.values())[:3]:
            check(v('admit',tx).get('accepted'),'intent')
        measure('queued')
        for v in seats.values(): v.stop()
        for n in ns['WITNESSES'][:2]: wallet.save_wallet(work/n,roles[n].keys)
        wallet.save_wallet(work/'client',client.keys)
        salt=uuid.uuid4().hex
        wallet.write_json(work/'handoff.json',dict(roster=roster,bindings=bindings,d=d,tx=tx,funded=funded,
            salt=salt,machine=record(salt),control=control))
        os.sync()
        print('Prepared disposable trial. Retain the state digest separately.',inventory())
        sys.exit(0)
    roster,bindings,d,tx,funded=[saved[k] for k in ('roster','bindings','d','tx','funded')]
    cfg=commission(roster)
    client=Reader(d,funded)
    client.keys=wallet.load_wallet(work/'client',ns['c'])
    client.owner=ns['visitor_id'](ns['policy'](client.keys))
    roles={}
    for n in ns['WITNESSES'][:2]:
        w=Operator.__new__(Operator)
        w.name=n
        w.keys=wallet.load_wallet(work/n,ns['c'])
        w.public=roster[n]
        check(w.public['keys']==ns['policy'](w.keys)['keys'],'witness')
        w.profile=cfg
        w.chain=client.current.fork()
        w.node=None
        w.last=client.anchor
        w.pending={}
        w.wkeys=ns['history'].validate_policy(cfg['policy'],cfg['pin'],ns['c'])
        roles[n]=w
    for n,v in seats.items():
        v.start(bindings[n])
        v('restore',roster,d['checkpoints'][-1])
    save('host',dict(before=old,after=now,control=control))
    paid=certify(tx,True)
    measure('paid')
    reboot('settled')
    next_tx=payment(paid,5)
    final=certify(next_tx)
    end=measure('final')
    for v in seats.values(): v.stop()
    for r in end.values(): check(not r['pending'],'queue')
    boots={n:v.records for n,v in seats.items()}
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
    save('summary',dict(mode='control' if control else 'host',runtime=pin,bindings=bindings,chain=cfg['chain'],tip=result['tip'],
        pending=digest(tx),fresh=digest(next_tx),final=70,recipient=14,fees=41,total=10000))
    shutil.copyfile(kit/'runtime.json',out/'runtime.json')
    print('PASS','control' if control else 'host',flush=True)
