import hashlib,json,os,sys,tempfile,time,subprocess,pathlib
base, runtime=map(pathlib.Path,sys.argv[1:])
cmd=[str(runtime),str(base/'host.mjs')]
with tempfile.TemporaryDirectory(dir=base) as temp:
 p=pathlib.Path(temp)
 pts=[]
 for n in ('self','a','mirror','client'):
  d=p/n;d.mkdir(mode=0o700)
  out=subprocess.check_output(cmd+['enroll',str(d)],text=True).strip()
  pts.append((d,out))
 me,a,mi,c=[{'id':y,'ip':'10.253.253.'+str(i+1),'port':4401} for i,(x,y) in enumerate(pts)]
 now=int(time.time()*1000)
 state=pts[0][0]
 body=json.dumps({'v':'four-test-1','room':'a'*64,'start':now-1000,'end':now+20000,
  'root':'bafkrei'+'a'*52,'role':'b','me':me,'peers':{'a':a,'mirror':mi,'client':c}},separators=(',',':')).encode()
 digest=hashlib.sha256(body).hexdigest()
 (state/'plan.json').write_bytes(body)
 stopped=state/'STOP'
 stopped.write_text('prior STOP fixture')
 def start():
  r=subprocess.run(cmd+['start',str(state),digest],capture_output=True,text=True,timeout=10)
  assert r.returncode!=0 and 'listening' not in r.stdout,(r.stdout,r.stderr)
  return json.loads(r.stderr.strip().splitlines()[-1])
 assert start()=={'event':'hold','phase':'plan','reason':'refused-or-unconfirmed','withdrawalUnconfirmed':False}
 assert stopped.read_text()=='prior STOP fixture' and not (state/'window.db').exists()
 state=pts[1][0]  # separate fresh trial identity/state; do not remove STOP on the prior state
 body=json.dumps({'v':'four-test-1','room':'b'*64,'start':now-1000,'end':now+20000,
  'root':'bafkrei'+'a'*52,'role':'b','me':a,'peers':{'a':me,'mirror':mi,'client':c}},separators=(',',':')).encode()
 digest=hashlib.sha256(body).hexdigest()
 (state/'plan.json').write_bytes(body)
 r=start()
 assert r['phase']=='source-address' and not r['withdrawalUnconfirmed'],r
 assert not (state/'window.db').exists()
 assert stopped.exists()
 print('PASS: actual host.mjs start retained STOP; fresh B refused at source-address before ledger/listener')
