"""Private TEST only. Feed only audited archives to the single-host mirror exercise."""
from pathlib import Path
import argparse,hashlib,json,subprocess,sys,os
p=argparse.ArgumentParser()
p.add_argument('archive',type=Path)
p.add_argument('output',type=Path)
for name in ['source','sha256','chain','node']:
    p.add_argument('--'+name,required=True)
a=p.parse_args()
os.umask(0o077)
here=Path(__file__).resolve().parent
transport=here/'transport'
a.output.mkdir(mode=0o700)
def audit(path):
    return json.loads(subprocess.check_output([sys.executable,'-I','-B',here/'check_newcomer.py',path,
        '--source',a.source,'--sha256',a.sha256,'--chain',a.chain],timeout=300))
def save(name,data):
    with (a.output/name).open('x') as f:
        json.dump(data,f,sort_keys=True,indent=2)
def node(script,*args):
    return subprocess.check_output([a.node,transport/script,*args],text=True,timeout=180)
baseline=audit(a.archive)
save('audit.json',baseline)
print('Verified original / Original vérifié',flush=True)
directory=a.output/'network'
initial=json.loads(node('trial.mjs',a.archive,directory,a.chain))
cid=initial['cid']
replica=directory/'replica'
cold=json.loads(node('readback.mjs',replica,cid))
if cold['cid']!=cid or cold['peersStarted']!=0:
    raise ValueError('Cold reopen failed')
routes=list(map(json.loads,node('routes.mjs',replica,a.chain,cid,a.output).splitlines()))
if [r['label'] for r in routes]!=['direct','relay-a','relay-b','gateway']:
    raise ValueError('Incomplete routes')
for row in routes:
    path=a.output/(row['label']+'.bin')
    if row['sha256']!=a.sha256 or audit(path)!=baseline:
        raise ValueError('Independent replay disagreement')
    print(row['label'],row['ms'],'ms',flush=True)
    row['nativeReplay']=True
save('routes.json',dict(initial=initial,cold=cold,routes=routes))
