"""Explicitly pinned TEST replay and payment lookup. Only the new-test command produces signatures."""
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

D=Path(__file__).resolve().parent
ARCHIVE='8cd20b08843f7cb860387dc6d88e6ebb0c00e59cf84277520c4e6dc305560fde'
CHECKPOINT='fc7c02a96d6762dce45b0320c54f0face21a83ba99a76710d84547fc9b00d2ef'
LOCK='b776950df47807b71bcc4383459cf1e886d8dc523733824b2128bb9a87b97ccd'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def need(ok,reason):
    if not ok:raise ValueError(reason)
def read(path):return json.loads(path.read_bytes())
def load(folder):
    archive=D/'Native-TEST-56.zip'
    need(sha(archive)==ARCHIVE,'wrong archive')
    with zipfile.ZipFile(archive) as z:
        hashes=dict((path,checksum) for checksum,path in (r.split('  ',1) for r in z.read('SHA256SUMS').decode().splitlines()))
        need(len(z.infolist())==68 and set(z.namelist())==set(hashes)|{'SHA256SUMS'} and len(hashes)==67,'archive inventory')
        for n,expected in hashes.items():
            need(n.startswith('run/') and '..' not in Path(n).parts,'member path')
            out=folder/n
            out.parent.mkdir(exist_ok=True,parents=True)
            with out.open('xb') as f:f.write(z.read(n))
            need(sha(out)==expected,'member mismatch')
    return folder/'run'
def engine(folder,bases):
    need(sha(D/'source-lock.json')==LOCK,'untrusted dependency inventory')
    for path,meta in read(D/'source-lock.json').items():
        which,sub=path.split('/',1)
        item=bases[which]/sub
        need(item.is_file() and not item.is_symlink(),'missing '+path)
        out=folder/path
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(item,out)
        need(sha(out)==meta['sha256'],'dependency changed '+path)
    return os.pathsep.join(str(folder/n) for n in ['source','fly/products/alpha-genesis-harness/bridge'])
def receipt(fin,tx):
    matches=[(job,row) for job,row in fin['jobs'].items() if row.get('payment')==tx and row['status']=='settled']
    need(len(matches)==1,'unknown or unsettled payment. Do not resend.')
    identity,row=matches[0]
    h=fin['heights'][row['closed_height']-1]
    need(h['transactions'][0]['id']==tx and h['transactions'][0]['action']=='job_settle','wrong original')
    return {'scope':'isolated TEST only','height':h['height'],'chain':fin['pin']['chain_id'],'block':h['tip'],
            'root':h['root'],'job':identity,'original':tx,'payee':row['worker'],'amount':row['amount']}
def run():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['replay','lookup','new-test'])
    parser.add_argument('--transaction')
    parser.add_argument('--sovereign',type=Path,default=D.parent.parent/'source')
    parser.add_argument('--flywheel',type=Path,default=D.parent.parent/'fly')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--input',type=Path)
    parser.add_argument('--pin')
    args=parser.parse_args()
    need(bool(args.transaction)==(args.command=='lookup'),'lookup needs an original --transaction')
    need(bool(args.pin)==bool(args.input),'fresh replay requires --input and --pin')
    need((args.command=='new-test')==bool(args.output) and not (args.input and args.output),'use a fresh --output for new-test')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        env=dict(os.environ,PYTHONPATH=engine(tmp,{'source':args.sovereign.resolve(),'fly':args.flywheel.resolve()}),
                 PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
        original=load(tmp)
        need(sha(original/'pin.json')==CHECKPOINT,'wrong origin')
        plan=read(original/'plan.json')
        for name,ref in plan.items():
            p=D/name
            if name in ['range.py','check.py','work.json']:
                p=D.parent/'work'/('terms.json' if name=='work.json' else name)
            need(sha(p)==ref,'untrusted production material '+name)
        def call(name,*params):
            return [sys.executable,'-Bs',str(D/name),*map(str,params)]
        head=CHECKPOINT
        folder=original
        if args.input:
            folder=args.input.resolve()
            head=args.pin
        if args.output:
            folder=args.output.resolve()
            need(not folder.exists(),'fresh directory only')
            subprocess.run(call('produce.py',folder),env=env,check=True)
            head=sha(folder/'pin.json')
            print(json.dumps({'checkpoint':head,'height':read(folder/'pin.json')['height']}),flush=True)
        need(sha(folder/'pin.json')==head and read(folder/'plan.json')==plan,'untrusted checkpoint or plan')
        fin=json.loads(subprocess.check_output(call('audit.py',folder),env=env))
        need(fin['status']=='PASS','financial replay')
        if folder==original:need(fin==read(D/'accounting.json'),'financial divergence')
        if args.command=='lookup':
            print(json.dumps(receipt(fin,args.transaction),indent=2,sort_keys=True))
            return
        result=json.loads(subprocess.check_output(call('verify.py',folder,head),env=env))
        need(result['status']=='PASS','evidence replay')
        if folder==original:need(result==read(D/'verification.json'),'delivery divergence')
        paid=[receipt(fin,row['payment']) for row in result['paid'].values()]
        need([x['amount'] for x in paid]==[2000,3500,3500],'wrong service amounts')
        for t in ['0'*64,fin['jobs']['check-B']['payment'],fin['jobs']['deficient']['payment']]:
            try:receipt(fin,t)
            except ValueError:continue
            raise ValueError('a failed or absent order was accepted as a settlement')
        print(json.dumps({'status':'PASS','checkpoint':head,'totals':fin['totals'],'settlements':paid,
                          'negative_payment_tests':3,'scope':'technical TEST, no commercial authority'},indent=2))
if __name__=='__main__':run()
