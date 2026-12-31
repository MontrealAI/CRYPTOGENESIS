"""External private inputs required. Cold historical receipt verification with no wallet."""
import json,sys,hashlib,tempfile,zipfile,shutil,time,os,subprocess
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
def trial(archive,source):
 zsha=sha(archive.read_bytes())
 assert zsha=='c604ae65dc1ad869f16b9817dd005699499113382248b0382b7fe044f8ec6212'
 rows=[]
 with zipfile.ZipFile(archive) as z:
    a=json.loads(z.read('installed-bridge-v2/summary.json'))
    whl=next(s for s in z.namelist() if '/' not in s and s.endswith('.whl'))
    w=sha(z.read(whl))
    assert w=='61a0af8f68c5e9ee861f3692e7a3f7e9ae5a4d481c70ce48edd228515c10f86b'
    for key,expected in [('returned_original',888),('returned_new',123)]:
        tx=a[key]['match']['transaction_id']
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            z.extract(whl,d)
            subprocess.run([sys.executable,'-IB','-m','pip','install','-q','--no-index','--no-deps','--no-compile','--target',str(d/'module'),str(d/whl)],check=True)
            for name in z.namelist():
                if name.startswith('launch-adapter/') and name.endswith('.py') or name=='R3.18-source-commitments.json':z.extract(name,d)
            for name,pin in json.loads(z.read('R3.18-source-commitments.json'))['exact_source_sha256'].items():
                assert Path(name).name==name and sha((source/name).read_bytes())==pin
                shutil.copyfile(source/name,d/name)
            for name in ['origin','opening-prior','witness-roster']+[s for i in range(1,6) for s in [str(i),'witness-'+str(i)]]:
                z.extract('installed-bridge-v2/'+name,d)
            t=time.monotonic()
            y=json.loads(subprocess.check_output([sys.executable,'-B','launch_role_rehearsal.py','recover',str(d/'installed-bridge-v2'),str(d/'R3.18-source-commitments.json'),a['origin'],a['tip'],'5',a['roster_pin'],tx],cwd=d/'launch-adapter',env=dict(os.environ,HOME=tmp,PYTHONPATH=str(d/'module'))))
            assert y==a[key] and y['supply_atoms']==10**18 and y['match']['body']['payload']['amount']==expected
            rows.append(dict(id=tx,amount=expected,height=y['match']['height'],fee=y['match']['body']['payload']['fee'],seconds=round(time.monotonic()-t,3)))
 return dict(archive=zsha,wheel=w,history=5,supply_atoms=10**18,independent_host=False,results=rows)
if __name__=='__main__':
 assert __debug__
 print(json.dumps(trial(*map(Path,sys.argv[1:])),indent=1))
