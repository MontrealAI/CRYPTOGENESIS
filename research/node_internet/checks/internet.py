from pathlib import Path
import json,sys,os,hashlib,subprocess,time
r=Path('resume');r.mkdir(mode=0o700,exist_ok=True)
cmd=['node','--use-system-ca','--use-env-proxy','Internet.cjs','--home',str(r),'--receipt','352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0']
def run(*args,status=0):
 p=subprocess.run(cmd+list(args),stdout=subprocess.PIPE,timeout=180)
 result=json.loads(p.stdout)
 print(result['status'],result['transport'],flush=True)
 assert p.returncode==status
 return result
first=run();os.rename(r,"initial");r.mkdir(mode=0o700);q=subprocess.Popen(cmd,stdout=subprocess.DEVNULL)
while len(list(r.glob('*.bin')))<5:
 assert q.poll() is None
 time.sleep(0.015)
q.kill();q.wait();parts=list(r.glob('*.bin'))
print('kill',q.returncode,len(parts),flush=True)
assert not (r/'verified.json').exists()
parts[0].write_bytes(b'bad')
again=run()
assert again['transport']['reused']==len(parts)-1 and again['transport']['invalidLocal']==1
(r/'TEST-Y-H15.zip').unlink()
back=run('--only')
assert back['transport']['received']==0 and back['transport']['reused']==31
assert back['receipts']==again['receipts'] and back['receipts'][0]['height']==13 and back['signatures']==180
assert hashlib.sha256((r/'TEST-Y-H15.zip').read_bytes()).hexdigest()==again['archive_sha256']
out={'node':subprocess.check_output(['node','-v'],text=True).strip(),'script_sha256':hashlib.sha256(Path('Internet.cjs').read_bytes()).hexdigest(),'first':first,'killed_after_records':len(parts),'killed_exit':q.returncode,'resumed':again,'archive_deleted_and_offline':back,'independent_administration':False,'routes':'Two Internet paths, one hosting organization. No current peer height or freshness.'}
Path('wan.json').write_text(json.dumps(out,indent=2)+'\n')
