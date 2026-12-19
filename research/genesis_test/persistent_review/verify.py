"""Only run from an independently authenticated archive. Use python3 -ISB."""
import hashlib,json,sys
from pathlib import Path
from copy import deepcopy
P=Path(__file__).resolve().parent
R=P/'candidate'
E=P/'results'
def require(ok,label):
    if not ok: raise ValueError(label)
def raw(x): return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(x): return hashlib.sha256(x).hexdigest()
def read(p): return json.loads(p.read_bytes())
def verify(pin):
    content=(P/'manifest.json').read_bytes()
    require(sha(content)==pin,'review pin')
    manifest=json.loads(content)
    files={}
    for f in P.rglob('*'):
        require(not f.is_symlink(),'linked file')
        if f.is_file() and f!=P/'manifest.json': files[str(f.relative_to(P))]=sha(f.read_bytes())
    require(files==manifest['files'],'archive files')
    sys.path.insert(0,str(R))
    from build import build
    from source import BASE,TIP,git
    from review import replay
    core,worker,delta=build()
    require(core==(R/'web/core.zip').read_bytes() and worker==(R/'web/worker.js').read_bytes(),'browser build')
    require(delta==read(R/'selection.json') and len(delta)==14,'selection')
    require(list(BASE)==manifest['source'] and list(TIP)==manifest['adapter_source'],'source')
    for k,entry in delta.items():
        require(git('blob',(P/'integrated'/k).read_bytes())==entry['test'],'integrated comparison')
    session=read(E/'session.json')
    runtime=read(R/'runtime.json')
    require(sha(raw(runtime))==session['runtime']==manifest['runtime'],'runtime')
    for k,h in runtime['files'].items(): require(files['candidate/'+k]==h,k)
    d=read(E/'history.json')
    cfg={k:d[k] for k in ('genesis','policy','chain','pin')}
    require(sha(raw(cfg))==session['profile'],'profile')
    seats=cfg['genesis']['validators']
    require(set(seats)==set(session['bindings']) and len(seats)==4,'roster')
    proof=read(E/'browser.json')
    require(sha(raw(cfg['genesis']))==proof['genesis_sha256'],'genesis')
    for stage,h in [('before',0),('funded',2),('pending',2),('settled',3),('reopened',3)]:
        readings=read(E/(stage+'.json'))
        require(set(readings)==set(seats),'measurement roster')
        for name,m in readings.items():
            require(m['seat']==name and m['height']==h and m['runtime']==session['runtime'],'seat')
            identity=session['roster'][name]
            require(identity['vote']==seats[name] and sha(raw(identity))==m['identity'],'vote policy')
            require(m['profile']==session['profile'] and session['bindings'][name]==sha(raw(dict(
                runtime=m['runtime'],seat=name,profile=m['profile'],identity=m['identity']))),'seat pin')
            require(runtime['executable']==m['executable'],'python')
            if h:
                st=d['checkpoints'][h-1]['statement']
                require((m['tip'],m['state'])==(st['block_id'],st['state_root']),'restored state')
            expected=[proof['check']['id']] if stage=='pending' and name in ('seat-a','seat-b','seat-c') else []
            require(m['pending']==expected,'queue')
            for k,v in m['files'].items():
                if k.startswith('kit/'): require(runtime['files'][k[4:]]==v,'loaded source')
            for key in ['baseline/cryptogenesis/ledger.py','baseline/qualification/unified_network.py',
                        'lib/libcrypto.so.3','service.py','web/port.py','web/field.py']:
                require('kit/'+key in m['files'],'missing measurement')
    require(len(read(E/'refusals.json'))==8,'startup refusals')
    sys.path.insert(0,str(R/'baseline'))
    reported=read(E/'replay.json')
    pins=read(E/'pins.json')
    print(json.dumps(replay(d,proof,reported,pins),sort_keys=True),flush=True)
    for case in ['chain','receipt','quorum','signature']:
        bad=deepcopy(d)
        cert=bad['seals'][-1]['native_block']['certificate']
        if case=='chain': bad['chain']='0'*64
        if case=='receipt': bad['receipts'][-1][0]['packet']={}
        if case=='quorum': cert.popitem()
        if case=='signature':
            sig=next(iter(cert.values()))
            k=next(iter(sig))
            sig[k]=('B' if sig[k][0]=='A' else 'A')+sig[k][1:]
        try: replay(bad,proof,reported,pins)
        except ValueError as e: print(case,'refused',str(e)[:100])
        else: raise ValueError('accepted '+case)
    print('PASS historical verification only. No field commissioning or Founder approval.')
if __name__=='__main__':
    require(sys.flags.no_site and sys.flags.isolated and sys.dont_write_bytecode,'use -ISB')
    verify(sys.argv[1])
