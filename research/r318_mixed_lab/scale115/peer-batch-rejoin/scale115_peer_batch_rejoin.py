"""Keyless returning replicas of exact two-height native TEST history.
Two local HTTP proof mirrors; deliberate stale manifest, corrupt, missing and
truncated frames. No new signing identity, block, genesis or external operator."""
import multiprocessing as mp,time,json,sys,os,tempfile
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.client import HTTPConnection
from contextlib import suppress
from cryptogenesis import codec,crypto,ledger as L
from cryptogenesis.submission import transaction_id
from qualification.chained_peer import verify_seal
from committee_large_native_frames import FramedLedger,FramedStore,unpack,sha,need
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  body=self.server.payloads.get(self.path)
  with suppress(BrokenPipeError,ConnectionResetError):
   self.send_response(200 if body is not None else 404);self.send_header('Content-Length',str(len(body) if body is not None else 0));self.end_headers()
   if body is not None:self.wfile.write(body)
def serve(payloads):
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.payloads=payloads
 Thread(target=server.serve_forever,daemon=True).start();return server
def worker(args):
 index,dir_,ports,genesis_pin,manifest_pins,expected=args
 c=crypto.OpenSSLCrypto(memory_library='/lib/x86_64-linux-gnu/libcrypto.so.3')
 stats={'attempts':0,'bytes':0,'refusals':[]}
 def read(p,path,limit):
  stats['attempts']+=1;c=HTTPConnection('127.0.0.1',p,timeout=90)
  try:
   c.request('GET',path);r=c.getresponse()
   if r.status!=200:raise ValueError(f'HTTP_{r.status}')
   n=int(r.getheader('Content-Length'));need(0<n<=limit,'CONTENT_LENGTH')
   raw=r.read(n+1);stats['bytes']+=len(raw);need(len(raw)==n,'TRUNCATED_HTTP');return raw
  finally:c.close()
 def match(path,pin,limit,allowed=ports,exact_size=None):
  for i,p in enumerate(allowed):
   try:
    raw=read(p,path,limit)
    if exact_size is not None:need(len(raw)==exact_size,'SIZE')
    need(sha(raw)==pin,'HASH')
    return raw
   except (ValueError,OSError,TimeoutError) as exc:
    stats['refusals'].append(dict(path=path,mirror=i+1,reason=str(exc)))
  raise ValueError('NO_AUTHENTIC_MIRROR '+path)
 genesis=codec.loads(match('/genesis.json',genesis_pin,codec.MAX_BYTES));base=FramedLedger(genesis,c)
 root=Path(dir_)/str(index);root.mkdir(mode=0o700)
 store=FramedStore(root,genesis,crypto=c)
 # Verify exact stale parent refusal before any frame request.
 bad=match('/h2/manifest',manifest_pins[1],codec.MAX_BYTES)
 calls=[]
 try:unpack(base,bad,lambda i,n:calls.append(i))
 except ValueError:need(not calls,'STALE_PARENT_BEFORE_FETCH')
 else:raise ValueError('STALE_PARENT_ACCEPTED')
 # Deliberately remove healthy mirror. Must not commit any partial proof.
 m1=match('/h1/manifest',manifest_pins[0],codec.MAX_BYTES);d1=codec.loads(m1)
 def fetch_for(d,height,allowed):
  def get(i,n):return match(f'/h{height}/frame/{i}',d['frames'][i]['sha256'],codec.MAX_BYTES,allowed,n)
  return get
 try:unpack(base,m1,fetch_for(d1,1,ports[:1]))
 except ValueError:need(store.ledger.height==0,'NO_PARTIAL_COMMIT')
 else:raise ValueError('FAILED_MIRROR_ACCEPTED')
 # Restore access to mirror 2 and reconstruct across sources.
 before=stats['attempts'];observations=[]
 for h in (1,2):
  m=match(f'/h{h}/manifest',manifest_pins[h-1],codec.MAX_BYTES);d=codec.loads(m)
  raw=unpack(base,m,fetch_for(d,h,ports));native=verify_seal(base,raw)
  store.commit(raw['native_block']);need(store.ledger.tip==native.tip and store.ledger.state==native.state,'STORE_NATIVE_MATCH')
  observations.append(dict(height=h,tip=native.tip,state=native.state_commitment()))
  base=native
 store.close();store=FramedStore(root,genesis,crypto=c);seen={}
 for h in (1,2):
  for item in store.block(h)['body']['transactions']:
   t=transaction_id(item);need(t not in seen,'DUPLICATE');seen[t]=h
 balances={k:v['balance'] for k,v in store.ledger.state['accounts'].items()}
 need(seen==expected['receipt_ids'] and balances==expected['final_balances'] and store.ledger.tip==expected['rows'][-1]['tip'],'EXACT_RECOVERY')
 result=dict(replica=index,pid=os.getpid(),tip=store.ledger.tip,state=store.ledger.state_commitment(),receipt_count=len(seen),receipt_ids=seen,balances=balances,observations=observations,stale_parent_refused_before_fetch=True,unavailable_mirror_no_partial_commit=True,successful_recovery_attempts=stats['attempts']-before,**stats)
 store.close();return result
def main(proof,out):
 root=Path(proof);out=Path(out);out.mkdir();t=time.monotonic()
 good={'/genesis.json':(root/'genesis.json').read_bytes()};pins=[]
 for h in (1,2):
  p=root/f'height-{h}';d=(p/'seal-manifest.json').read_bytes();pins.append(sha(d));good[f'/h{h}/manifest']=d
  for i,f in enumerate(sorted(p.glob('frame-*.bin'))):good[f'/h{h}/frame/{i}']=f.read_bytes()
 primary=dict(good)
 # Stale H2 manifest; corrupt, unavailable, and truncated proof frames.
 primary['/h2/manifest']=good['/h1/manifest']
 q=bytearray(good['/h1/frame/0']);q[0]^=1;primary['/h1/frame/0']=bytes(q);primary.pop('/h1/frame/2')
 primary['/h2/frame/1']=good['/h2/frame/1'][:-1];primary.pop('/h2/frame/3')
 first,second=serve(primary),serve(good);ports=(first.server_port,second.server_port)
 expected=codec.loads((root/'independent.json').read_bytes())
 try:
  with tempfile.TemporaryDirectory(prefix='private-rejoin-',dir=out.parent) as home:
   ctx=mp.get_context('spawn');pool=ctx.Pool(processes=38)
   try:
    rows=pool.map(worker,[(i,home,ports,sha(good['/genesis.json']),pins,expected) for i in range(38)],chunksize=1)
   finally:pool.close();pool.join()
   need(len(rows)==len({x['pid'] for x in rows})==38,'DISTINCT_REPLICA_PROCESSES')
   need(len({x['tip'] for x in rows})==len({x['state'] for x in rows})==1,'ALL_AGREE')
   need(all(x['receipt_count']==12 and sum(x['balances'].values())==1000000000 for x in rows),'RECEIPTS_SUPPLY')
   result=dict(scope='38 distinct keyless recovery replica processes, fixed previously certified two-height TEST origin, two loopback HTTP mirrors common control, no new signing or block',replicas=rows,total_replicas=38,prior_active_peers=77,receipt_count=12,all_recovered=True,total_http_attempts=sum(x['attempts'] for x in rows),total_http_bytes=sum(x['bytes'] for x in rows),total_refusals=sum(len(x['refusals']) for x in rows),elapsed_ms=round((time.monotonic()-t)*1000))
   (out/'summary.json').write_bytes(codec.canonical(result,max_bytes=codec.MAX_BYTES));print(json.dumps({k:v for k,v in result.items() if k!='replicas'}),flush=True)
 finally:
  first.shutdown();second.shutdown();first.server_close();second.server_close()
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
