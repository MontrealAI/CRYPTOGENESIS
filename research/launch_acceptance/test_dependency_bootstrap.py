"""Replay previously signed H26 Integration02 evidence; no key generation."""
import hashlib,http.server,io,json,os,socket,subprocess,sys,threading,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def sha(raw):return hashlib.sha256(raw).hexdigest()
def archive(z,exclude=(),overrides=None):
 overrides=overrides or {}; out=io.BytesIO()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as w:
    for n,raw in z.items():
      if n not in exclude:w.writestr(n,overrides.get(n,raw))
 return out.getvalue()
def server(files):
 class Handler(http.server.BaseHTTPRequestHandler):
  def log_message(self,*a):pass
  def do_GET(self):
   if self.path not in files:self.send_error(404);return
   raw=files[self.path];self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 s=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
 threading.Thread(target=s.serve_forever,daemon=True).start();return s,'http://127.0.0.1:'+str(s.server_port)
def run():
 proof=ROOT/'proof'; records={n.name:n.read_bytes() for n in [proof/'genesis.json',*[proof/f'{i:03}.json' for i in range(1,27)]]}
 p=(proof/'pins.json').read_bytes(); expected=json.loads(p); views=json.loads((proof/'views.json').read_bytes())
 receipt=json.loads((ROOT/'results/readback.json').read_bytes())['receipt']; assert receipt['height']==13
 with zipfile.ZipFile(ROOT.parent/'dependency-loss-input/NODE-WALLET-Integration-02.zip') as z:foreign=z.read('split/genesis.json')
 bad=json.loads(records['001.json']);bad['precommit']['signatures'].popitem()
 good=archive(records); stale=archive(records,exclude=('026.json',));pruned=archive(records,exclude=('001.json',))
 wrong=archive(records,overrides={'genesis.json':foreign}); corrupt=archive(records,overrides={'001.json':json.dumps(bad).encode()})
 assert good!=stale!=pruned!=wrong!=corrupt
 a,primary=server({'/status':json.dumps(views[25]['pin']).encode(),'/corrupt':corrupt,'/wrong':wrong,'/stale':stale,'/pruned':pruned,'/malformed':b'not a ZIP'})
 b,secondary=server({'/status':p,'/archive':good})
 # A separately copied offline status, validated against the independently retained SHA.
 pinfile=ROOT/'out-of-band-status.json'; pinfile.write_bytes(p)
 cases=[]
 def invoke(name,role,status,archives,expect_success):
  state=ROOT/('state-'+name);cmd=[sys.executable,'-IB',str(ROOT/'dependency_bootstrap.py'),'--runtime',str(ROOT/('installed-'+role)),
      '--status-sha',sha(p),'--receipt',receipt['id'],'--state',str(state),'--max-archive-bytes',str(len(good)+1024*1024),'--max-uncompressed-bytes',str(sum(map(len,records.values()))+1024*1024)]
  for s in status:cmd+=['--status',s]
  for x in archives:cmd+=['--archive',x]
  proc=subprocess.run(cmd,capture_output=True,text=True,timeout=240,env=dict(os.environ,CRYPTOGENESIS_BUNDLED_LIBCRYPTO='/usr/lib/x86_64-linux-gnu/libcrypto.so.3',CRYPTOGENESIS_LIBSODIUM='/usr/lib/x86_64-linux-gnu/libsodium.so.23'))
  out=json.loads(proc.stdout); assert (proc.returncode==0)==expect_success,(name,proc.stdout,proc.stderr)
  assert out['signing'] is False and out['live_service'] is False
  if expect_success:assert out['pin']==expected and out['receipt']==receipt and (state/'events.sqlite').is_file()
  else:assert not state.exists(),name
  cases.append(dict(case=name,role=role,result=out['status'],events=out['events'],receipt_exact=expect_success,head_exact=expect_success))
  print(name,out['status'],flush=True)
 try:
  invoke('wrong-stale-pruned-corrupt','node',[primary+'/status',secondary+'/status'],
         [primary+'/malformed',primary+'/wrong',primary+'/stale',primary+'/pruned',primary+'/corrupt',secondary+'/archive'],True)
  # Take the primary status/archive server completely offline before a blank reader joins.
  a.shutdown();a.server_close()
  invoke('primary-lost-cold-wallet','wallet',[primary+'/status',pinfile.as_uri()],
         [primary+'/archive',secondary+'/archive'],True)
  invoke('all-pins-lost','node',[primary+'/status',secondary+'/missing'],[secondary+'/archive'],False)
  b.shutdown();b.server_close()
  invoke('all-archives-lost','wallet',[pinfile.as_uri()],[primary+'/archive',secondary+'/archive'],False)
 finally:
  for s in (a,b):
   if s.fileno()!=-1:s.shutdown();s.server_close()
 out={'scope':'existing signed H26 private TEST archive, local loopback services, common administration','cases':cases,'pin_sha256':sha(p),
      'archive_sha256':sha(good),'history_height':expected['height'],'receipt_height':receipt['height'],'all_signing_disabled':True,'live_service':False}
 (ROOT/'dependency-bootstrap-results.json').write_text(json.dumps(out,indent=2))
 print(json.dumps(out,sort_keys=True))
if __name__=='__main__':run()
