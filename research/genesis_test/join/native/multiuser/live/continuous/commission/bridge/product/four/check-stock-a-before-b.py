#!/usr/bin/env python3
"""Stock A/B sequencing probe. Run unprivileged in a pre-isolated hosted TEST namespace with no default route."""
import argparse,hashlib,json,os,pathlib,sqlite3,subprocess,tempfile,time
from contextlib import ExitStack

OWN=['10.203.19.'+str(n) for n in range(11,16)]
LOCAL_PORT='4401'
TEST_ROOT='bafkrei'+'a'*52  # valid shape only; two relay roles never read a fixture
def must(ok,why):
    if not ok:raise RuntimeError(why)
def ms():return int(time.time()*1000)
def run(args,**kw):
    return subprocess.run(args,text=True,capture_output=True,timeout=10,**kw)
def live(ip):
    r=run(['ss','-H','-lnt'])
    must(r.returncode==0,'socket inventory denied')
    return any(ip+':'+LOCAL_PORT in row.split() for row in r.stdout.splitlines())
def event(path,role,what,start,end):
    for line in path.read_text().splitlines():
        try:x=json.loads(line)
        except ValueError:continue
        if x.get('event')==what and x.get('role')==role and isinstance(x.get('at'),int) and start<=x['at']<=min(end,ms()):
            return True
    return False
def stopped(path):
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        rows=db.execute('select stopped from budget where id=1').fetchall()
        return rows==[(1,)]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('installed',type=pathlib.Path)
    parser.add_argument('--expect-diagnostics',action='store_true')
    options=parser.parse_args()
    app=options.installed.resolve()
    must(os.getuid()!=0,'fail closed: requires non-root service owner')
    r=run(['ip','-j','address','show'])
    must(r.returncode==0,'network namespace inspection unavailable')
    interfaces=json.loads(r.stdout)
    names={i['ifname'] for i in interfaces}
    must(names=={'lo','c1test0','c1sink0'},'isolated test veth pair required; no external link')
    route4=run(['ip','-j','route','show','default'])
    route6=run(['ip','-j','-6','route','show','default'])
    must(route4.returncode==route6.returncode==0 and json.loads(route4.stdout)==json.loads(route6.stdout)==[],
         'default routes are not permitted')
    dev=next(i for i in interfaces if i['ifname']=='c1test0')
    actual={e.get('local') for e in dev.get('addr_info',[]) if e.get('prefixlen')==32}
    must(set(OWN)<=actual,'missing exact namespace TEST addresses')
    os.umask(0o077)
    def inventory():
        r=run(['sha256sum','--quiet','-c','FILES.sha256'],cwd=app)
        must(r.returncode==0,'published runtime inventory differs')
    inventory()
    node=[str(app/'node'),str(app/'host.mjs')]
    with tempfile.TemporaryDirectory(prefix='c1-stock-a-b-') as tmp:
        root=pathlib.Path(tmp).resolve()
        def prepare(case):
            d=root/case;d.mkdir()
            end=ms()+90000;start=ms()-250
            roles=['a','b','source','mirror','client']; ids={}
            for role,ip in zip(roles,OWN):
                s=d/role;s.mkdir(mode=0o700)
                result=run(node+['enroll',str(s)],cwd=app)
                must(result.returncode==0,'disposable signer-free enrollment failed')
                ids[role]={'id':result.stdout.strip(),'ip':ip,'port':4401}
            hashes={}
            for role,peers in [('a',['source','b','mirror','client']),('b',['a','mirror','client'])]:
                payload={'v':'four-test-1','room':hashlib.sha256(case.encode()).hexdigest(),
                    'start':start,'end':end,'root':TEST_ROOT,'role':role,'me':ids[role],
                    'peers':{n:ids[n] for n in peers}}
                data=json.dumps(payload,separators=(',',':')).encode()
                state=d/role
                (state/'plan.json').write_bytes(data)
                hashes[role]=hashlib.sha256(data).hexdigest()
                must(run(node+['initialize',str(state),hashes[role]],cwd=app).returncode==0,'initialize failed')
            return d,hashes,start,end
        def boot(d,pin,role,stack):
            out=stack.enter_context((d/(role+'.events')).open('w'))
            err=stack.enter_context((d/(role+'.stderr')).open('w'))
            p=subprocess.Popen(node+['start',str(d/role),pin[role]],cwd=app,stdout=out,stderr=err)
            def cleanup():
                if p.poll() is None:
                    p.terminate()
                    try:p.wait(timeout=4)
                    except subprocess.TimeoutExpired:p.kill();p.wait()
            stack.callback(cleanup)
            return p
        with ExitStack() as process:
            d,h,start,end=prepare('B-before-A')
            must(not live(OWN[0]) and not live(OWN[1]),'namespace not clean')
            b=boot(d,h,'b',process)
            must(b.wait(timeout=10)!=0,'stock B unexpectedly ready without A')
            must(not event(d/'b.events','b','listening',start,end) and not live(OWN[1]),'stock B readiness or surviving socket')
            must(stopped(d/'b'/'window.db'),'failed stock B did not persist halt')
            if options.expect_diagnostics:
                reports=[json.loads(l) for l in (d/'b.stderr').read_text().splitlines() if l.startswith('{')]
                must(len(reports)==1 and reports[0].get('phase')=='seed-authentication' and
                     reports[0].get('event')=='hold' and reports[0].get('withdrawalUnconfirmed') is False,
                     'corrected launcher did not preserve seed failure phase')
            replay=run(node+['start',str(d/'b'),h['b']],cwd=app)
            must(replay.returncode!=0 and not live(OWN[1]),'stopped plan could resume')
        with ExitStack() as process:
            d,h,start,end=prepare('A-ready-then-B')
            def wait_ready(p,role,ip):
                until=time.monotonic()+7
                while time.monotonic()<until:
                    must(p.poll() is None,'unexpected early role exit')
                    if event(d/(role+'.events'),role,'listening',start,end):
                        must(live(ip),'readiness event without bound socket')
                        return
                    time.sleep(.05)
                raise RuntimeError('missing authenticated stage readiness')
            primary=boot(d,h,'a',process);wait_ready(primary,'a',OWN[0])
            b=boot(d,h,'b',process);wait_ready(b,'b',OWN[1])
            for role,p,ip in [('b',b,OWN[1]),('a',primary,OWN[0])]:
                (d/role/'STOP').write_text('fixture supervisor withdrew\n')
                must(p.wait(timeout=8)==0 and stopped(d/role/'window.db'),'STOP or durable halt failed')
                must(event(d/(role+'.events'),role,'stopped',start,end) and not live(ip),'withdrawal unconfirmed')
        inventory()
    print(json.dumps({'scope':'candidate isolated Ubuntu TEST only' if options.expect_diagnostics else 'stock isolated Ubuntu TEST only','bWithoutARefused':True,
        'refusedPlanNotResumable':True,'aBarrierThenBBothBound':True,'durableStop':True,'runtimeInventoryUnchanged':True}))
if __name__=='__main__':main()
