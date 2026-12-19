"""Isolated TEST only. Five separate process identities on an isolated runner."""
import hashlib,json,os,sys,time,pathlib,tempfile,subprocess,signal,secrets
from pathlib import Path
app=Path(sys.argv[1]).resolve()
def check(ok,message):
    if not ok: raise RuntimeError(message)
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
def invoke(role,action,*args):
    return subprocess.run([app/'node',app/'host.mjs',action,home/role,*args],check=True,stdout=subprocess.PIPE,timeout=12,text=True).stdout.strip()
def events(role):
    return [json.loads(line) for line in (home/role/'log').read_text().splitlines()]
def wait(role,ev,limit=30):
    deadline=time.monotonic()+limit
    while time.monotonic()<deadline:
        for e in events(role):
            if e['event']==ev:return e
        check(ps[role].poll() is None,'stopped early '+role+' '+ev)
        time.sleep(.1)
    raise TimeoutError(role+' '+ev)
def stop(role):
    (home/role/'STOP').touch()
    check(ps[role].wait(timeout=8)==0,role+' withdrawal failed')
    last=wait(role,'stopped')
    if role in ('a','b'):check(last['circuits']==1,'unexpected circuits')
    if role in ('source','mirror'):check(last['serve']==10,'unexpected response count')
def start(role):
    with (home/role/'log').open('x') as log:
        ps[role]=subprocess.Popen([app/'node',app/'host.mjs','start',home/role,pins[role]],stdout=log)
os.umask(0o077)
with tempfile.TemporaryDirectory() as tmp:
    home=Path(tmp).resolve()
    ps={};pins={};endpoints={}
    roles=['a','b','source','mirror','client']
    for i,name in enumerate(roles,1):
        (home/name).mkdir()
        endpoints[name]={'ip':'10.213.18.'+str(i),'port':4401,'id':invoke(name,'enroll')}
    root=invoke('source','fixture')
    a,b,source,mirror,client=endpoints.values()
    route=f"/ip4/{b['ip']}/tcp/4401/p2p/{b['id']}/p2p-circuit/p2p/{mirror['id']}"
    endpoints['replacement']={'target':mirror['id'],'relay':b['id'],'circuitDigest':sha(route)}
    now=int(time.time()*1000)
    room=secrets.token_hex(32)
    for role,peers in zip(roles,['source b mirror client','a mirror client','a mirror','a source b client','a replacement'],strict=True):
        p={'v':'four-test-1','role':role,'me':endpoints[role],'room':room,'root':root,'start':now,'end':now+125000,'peers':{k:endpoints[k] for k in peers.split()}}
        data=json.dumps(p,separators=(',',':'))
        if role=='client':check(b['ip'] not in data and mirror['ip'] not in data,'survivor was preconfigured')
        (home/role/'plan.json').write_text(data)
        pins[role]=sha(data)
        invoke(role,'initialize',pins[role])
    try:
        for r in ['a','b']:start(r);wait(r,'listening')
        start('source');wait('source','serving')
        start('mirror');wait('mirror','empty')
        check(wait('mirror','verified')['root']==root,'mirror root')
        wait('mirror','serving')
        start('client');wait('client','empty');wait('client','learned-survivor')
        check(not any(e['event']=='verified' for e in events('client')),'early client')
        stop('source');stop('a')
        (home/'client'/'WITHDRAWN').write_text(pins['client'])
        check(wait('client','verified')['root']==root,'client root')
        check(ps['client'].wait(timeout=8)==0,'client exit')
        stop('mirror');stop('b')
        check(subprocess.run([app/'node',app/'host.mjs','start',home/'a',pins['a']],timeout=5,stderr=subprocess.DEVNULL).returncode!=0,'restart after stop')
        print('PASS: signed discovery via A without B endpoint, two authenticated circuits, fresh 10-CID recovery after A and source stopped, shutdown',flush=True)
    finally:
        for r,p in ps.items():
            if p.poll() is None:p.terminate()
            try:p.wait(timeout=4)
            except subprocess.TimeoutExpired:p.kill();p.wait()
            print(r,[e['event'] for e in events(r)],flush=True)
