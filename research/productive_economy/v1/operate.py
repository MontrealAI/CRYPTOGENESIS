"""Offline entry point using a pinned substrate and the HARNESS adapter. Never submits to a live endpoint."""
from pathlib import Path
import argparse, hashlib, json, os, subprocess, sys, tempfile, zipfile, shutil

R=Path(__file__).resolve().parent
PIN='6a33879eeb190b6b80e3ce59b5d631a5fb2a36619271b4f311796c5ef5e9e8b2'
LOCK='b776950df47807b71bcc4383459cf1e886d8dc523733824b2128bb9a87b97ccd'
ARCHIVE='03629a7646650f78df9f5113bbe20d9ffd9bd249fd8a2d66ed2cf08725689baa'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def need(ok,reason):
    if not ok:
        raise ValueError(reason)
def bootstrap():
    if not (R/'run').exists():
        choices=[R/'Evidence.zip',R/'Native-TEST-42.zip',R.parent.parent.parent/'docs/productive-economy/Evidence.zip',
                 R.parent.parent.parent/'docs/research/productive-economy/Evidence.zip']
        source=next((p for p in choices if p.is_file() and sha(p)==ARCHIVE),None)
        need(source,'place exact Evidence.zip beside operate.py')
        with zipfile.ZipFile(source) as z, tempfile.TemporaryDirectory(dir=R) as folder:
            for name in z.namelist():
                if not name.startswith('run/'):continue
                need('..' not in Path(name).parts and not Path(name).is_absolute(),'invalid member')
                z.extract(name,folder)
            need(sha(Path(folder)/'run/pin.json')==PIN,'origin')
            (Path(folder)/'run').rename(R/'run')
    if not (R/'public').exists():
        from review import orders,inspect_archive
        spec=orders()
        with tempfile.TemporaryDirectory(dir=R) as tmp:
            stage=Path(tmp)/'public'
            stage.mkdir()
            for batch,names in spec['batches'].items():
                p,=(R/'run'/batch).glob('records.*')
                for n,b in inspect_archive(p.read_bytes(),{n:spec['files'][n] for n in names}).items():
                    with (stage/n).open('xb') as out:out.write(b)
            stage.rename(R/'public')
def check_inputs():
    need(sha(R/'run/pin.json')==PIN and sha(R/'source-lock.json')==LOCK,'wrong trial or source list')
    plan=json.loads((R/'run/plan.json').read_bytes())
    for n in ['cycle.py','terms.json','review.py','pack.py','repair_review.py','acceptance.md','repair-policy.md','work.json']:
        need(sha(R/n)==plan[n],n+' changed')
    baseline=json.loads((R/'baseline.json').read_bytes())
    need(list(sorted(baseline['reference_allocations'].values()))==[52200000,97800000,150000000,200000000,500000000]
         and sum(baseline['reference_allocations'].values())==baseline['reference_supply_sov']==10**9 and
         baseline['decimals']==9 and list(baseline['r318_review_metadata_only'][k] for k in ('clauses','schedules','operational_HOLD'))==[210,34,163],
         'reference invariants')
def run():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=['restore','inspect','replay','new-test','study'])
    cli.add_argument('--sovereign',type=Path,default=R.parent/'source')
    cli.add_argument('--flywheel',type=Path,default=R.parent/'fly')
    cli.add_argument('--output',type=Path)
    cli.add_argument('--input',type=Path,help='completed new-test directory to verify without signing')
    cli.add_argument('--pin',help='independently recorded SHA-256 of the new-test pin.json')
    args=cli.parse_args()
    if args.input is not None or args.pin is not None:
        need(args.action=='replay' and args.input and args.pin,'--input and --pin require replay and each other')
    need(not args.output or args.action=='new-test','--output is exclusive to new-test')
    bootstrap()
    check_inputs()
    def report(file,**kw):
        print(json.dumps(dict(stage=file,**kw),sort_keys=True),flush=True)
    def call(folder,name,*params):
        return subprocess.check_output([sys.executable,'-Bs',str(folder/name),*map(str,params)],cwd=folder)
    if args.action=='restore':
        report('restore',public_files=len(list((R/'public').iterdir())),height=42)
        return
    if args.action=='study':
        for name in ['study.py','scenarios.py','verify.py','incentives.py','scaling.py','check_scale.py']:
            call(R/'economics',name)
            report(name,verified=True)
        return
    if args.action=='inspect':
        h=json.loads(call(R,'check_h15.py','--from-ranges',R/'run'))
        need(h==json.loads((R/'historical-check.json').read_bytes()),'historical comparison')
        need(sha(R/'run/results.json')=='857f230acecc95e1a89d7b51e31d2e9d5155634e8e22c89dc4407a954e01b036','result bytes')
        rows=json.loads((R/'run/results.json').read_bytes())['orders']
        need([row['agreement']['milestone'] for row in rows]==['H05','H10','H15'],'all milestones required')
        for row in rows:
            b=row['agreement']['milestone']
            file,=(R/'run'/b).glob('records.*')
            tests=[json.loads(call(R,s,b,f)) for s,f in [('review.py',file),('repair_review.py',file.parent/'repair.xor')]]
            need(tests==row['tests'],'delivery divergence')
            report(b,tests=tests)
        report('historical',valid=h['signatures_verified'],alterations_refused=h['altered_refused'])
        return
    need(sys.platform=='linux','native replay requires Linux')
    roots={'source':args.sovereign.resolve(),'fly':args.flywheel.resolve()}
    # Only verified paths are exposed to the subprocess. Full checkout contents are not imported.
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        for name,m in json.loads((R/'source-lock.json').read_bytes()).items():
            key,part=name.split('/',1)
            src=roots[key]/part
            need(src.is_file() and not src.is_symlink(),f'missing {src}')
            dest=base/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dest)
            need(sha(dest)==m['sha256'],'untrusted '+name)
        os.environ['PYTHONPATH']=os.pathsep.join(map(str,[base/'source',base/'fly/products/alpha-genesis-harness/bridge']))
        if args.action=='new-test':
            need(args.output and not args.output.exists(),'choose a new output directory')
            out=args.output.resolve()
            subprocess.run([sys.executable,'-Bs',str(R/'cycle.py'),str(out)],cwd=R,check=True)
            checkpoint=sha(out/'pin.json')
            report('new-test',checkpoint=checkpoint,height=42)
        elif args.input:
            out=args.input.resolve()
            checkpoint=args.pin
            need(sha(out/'pin.json')==checkpoint,'fresh pin mismatch')
            need(sha(out/'plan.json')==sha(R/'run/plan.json'),'fresh source or policy mismatch')
        else:
            out=R/'run'
            checkpoint=PIN
        for filename,tool,extra in [('reconciled.json','audit.py',[]),('verification.json','verify.py',[checkpoint])]:
            actual=json.loads(call(R,tool,out,*extra))
            need(actual['status']=='PASS',tool)
            if args.action=='replay' and not args.input:
                need(actual==json.loads((R/filename).read_bytes()),'readback differs '+tool)
            elif args.action=='new-test':
                with (out/filename).open('x') as f:json.dump(actual,f,sort_keys=True,indent=2)
            report(tool,checkpoint=checkpoint,status='PASS')
if __name__=='__main__':run()
