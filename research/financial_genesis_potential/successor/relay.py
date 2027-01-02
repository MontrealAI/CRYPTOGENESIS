"""Reproduce two disposable chains, or verify just their public evidence on another host."""
from pathlib import Path
import hashlib,sys,os,json,tempfile,shutil,subprocess,platform
assert __debug__
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'field'))
import verify as field
FILES=sorted(['historical-study/record.json','historical-study/terminal.archive','successor/record.json','successor/terminal.archive','successor/receipt.json'])
def content(folder):
 records=[]
 actual=sorted(str(f.relative_to(folder)) for f in folder.rglob('*') if f.is_file())
 assert actual==FILES,(actual,FILES)
 for n in actual:
  f=folder/n
  assert not f.is_symlink() and f.stat().st_size<6000000
  data=f.read_bytes()
  assert b'PRIVATE KEY' not in data and b'"private_key"' not in data
  records.append(hashlib.sha256(data).hexdigest()+'  '+n+'\n')
 return hashlib.sha256(''.join(records).encode()).hexdigest()
def check(folder,pin):
 assert content(folder)==pin
 assert field.audit(folder)==json.loads((root/'field/results.json').read_bytes())
 receipt=json.loads((folder/'successor/receipt.json').read_bytes())
 result=json.loads((folder/'successor/record.json').read_bytes())['states']
 assert receipt['origin']==result[0]['origin'] and receipt['block_id']==result[4]['head']
 assert len(result)==11 and receipt['amount']==2300
 print('Verified',platform.machine(),pin,'H10 ancestor receipt H4',receipt['amount'],'atoms',receipt['origin'][:20],result[-1]['head'][:20],flush=True)
if __name__=='__main__':
 mode=sys.argv[1];folder=Path(sys.argv[2]).resolve()
 if mode=='produce':
  folder.mkdir()
  with tempfile.TemporaryDirectory() as d:
   field.fresh(Path(d),None)
   for n in FILES:
    (folder/n).parent.mkdir(exist_ok=True)
    shutil.copyfile(Path(d)/n,folder/n)
  pin=content(folder);check(folder,pin)
  if 'GITHUB_OUTPUT' in os.environ:
   with open(os.environ['GITHUB_OUTPUT'],'a') as f:print('pin='+pin,file=f)
  print(pin)
 elif mode=='receive':check(folder,sys.argv[3])
 else:raise ValueError(mode)
