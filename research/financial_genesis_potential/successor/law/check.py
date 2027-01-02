"""Isolated tests with optional fresh signed records. No network, issuance or decision."""
import argparse,subprocess,json,sys,tempfile,hashlib,zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from itertools import product
if not __debug__:raise RuntimeError('Do not disable assertions')
here=Path(__file__).resolve().parent
def hx(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def runpath(path):
    # Run one verifier without importing the other interpreter into its process.
    def second():
        return json.loads(subprocess.check_output([sys.executable,'-B',str(here/'observer.py'),str(path)]))
    with ThreadPoolExecutor(max_workers=2) as pool:
        other=pool.submit(second)
        from seal import replay
        executed=replay(path)
        detached=other.result()
    assert set(executed)==set(detached)
    result={}
    for name,y in executed.items():
        o=detached[name]
        assert o['blocks']==y['height'] and o['roots']==y['height']+1
        assert o['issued']==sum(y['final'].values())==52200000000000000+sum(y['issued'].values())
        assert o['settled']==4 and o['rotations']==3
        result[name]=dict(y,observation=o)
    return result
def pins(path):
    out={}
    for p in sorted(path.glob('*.zip')):
        with zipfile.ZipFile(p) as z:
            out[p.stem]=dict(sha256=hx(p),**json.loads(z.read('pin.json')),head=json.loads(z.read('index.json'))[-1]['tip'])
    return out
def generate():
    from seal import create
    with tempfile.TemporaryDirectory() as d:
        path=Path(d);create(path)
        return pins(path),runpath(path)
def evidence(path,data,write):
    payload=(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
    if write:path.write_bytes(payload)
    assert path.read_bytes()==payload,path
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--public',action='store_true',help='regenerate from released sources only')
    ap.add_argument('--fresh',action='store_true',help='also generate independent specimens')
    ap.add_argument('--write',action='store_true',help='materialize in authoring copy only')
    args=ap.parse_args();assert not(args.write and args.public)
    children=['--public'] if args.public else (['--fresh'] if args.fresh else [])
    subprocess.run([sys.executable,'-B',str(here/'interlock.py'),*children],check=True)
    if args.public:
        _,out=generate()
    else:
        path=here/'histories'
        saved=pins(path)
        evidence(here/'identities.json',saved,args.write)
        out=runpath(path)
        import register
        summary=register.reconstruct(args.write)
        evidence(here/'scope.json',summary,args.write)
        print('Documentary checks and inherited controls:',summary,flush=True)
        if args.fresh:
            new,again=generate()
            assert out==again and all(saved[name]['origin']!=x['origin'] for name,x in new.items())
    data=dict(sources={x:hx(here/x) for x in ['seal.py','observer.py']},profiles=out,
       interpretation='Local TEST under common control. Independent acceptance remains HOLD.')
    evidence(here/'public.json',data,args.write)
    print('Native TEST',len(out),'profiles',sum(x['height'] for x in out.values()),'blocks',
       sum(x['observation']['roots'] for x in out.values()),'roots',sum(x['observation']['components'] for x in out.values()),
       'signature components',sum(len(x['refusals']) for x in out.values()),'refusal observations. Acceptance HOLD.')
