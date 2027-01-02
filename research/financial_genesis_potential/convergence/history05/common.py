import zipfile,os,sys,tempfile,itertools,json,hashlib,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(v,s):
    if not v:raise RuntimeError(s)
def install(d,historical_revision=None):
    # Rebuild just the historical modules in disposable directories. Never edit an installed reader.
    specs=get(ROOT/'sources.json')
    if historical_revision:
        sys.path.insert(0,str(ROOT.parents[1]/'successor'))
        from source_scope import historical_bytes,compare_current
        compare_current(ROOT.parents[3],specs['digests'],historical_revision)
    for role in ('NODE','WALLET'):
        for name,pin in specs['digests'].items():
            raw=historical_bytes(ROOT.parents[3],historical_revision,name) if historical_revision else (ROOT.parents[3]/name).read_bytes()
            if name in specs['reconstruction']:
                delta=specs['reconstruction'][name]
                check(hashlib.sha256(raw).hexdigest()==delta['source'],'unexpected base '+name)
                lines=raw.decode().splitlines(True)
                for i,j,repl in reversed(delta['edits']):lines[i:j]=[repl]
                raw=''.join(lines).encode()
            check(hashlib.sha256(raw).hexdigest()==pin,'different module '+name)
            dst=d/role/name;dst.parent.mkdir(exist_ok=True,parents=True);dst.write_bytes(raw)
        pkg=d/role/'necessity';pkg.mkdir()
        (pkg/'__init__.py').touch()
        for f in ('host.py','journal.py','monetary.py','native.py','reference.json'):shutil.copy(ROOT/f,pkg/f)
        (pkg/'role.py').write_text('ROLE="'+role+'"\n')
    os.environ.setdefault('CRYPTOGENESIS_BUNDLED_LIBCRYPTO','/usr/lib/x86_64-linux-gnu/libcrypto.so.3')
    sys.path.insert(0,str(d/'NODE'))
def matrix():
    # Assign exactly seven exercises per protected seat. No preference between eligible survivors.
    triples=[''.join(t) for t in itertools.combinations('1234567',3)]
    slots={}
    def insert(t,seen):
        for a in t:
            if a>'5':continue
            for j in range(7):
                u=a,j
                if u in seen:continue
                seen.add(u)
                if u not in slots or insert(slots[u],seen):slots[u]=t;return True
        return False
    for t in triples:check(insert(t,set()),'no assignment')
    return dict(sorted((t,'V'+a) for (a,j),t in slots.items()))
def get(p):return json.loads(p.read_bytes())
def put(p,x):p.write_text(json.dumps(x,indent=1,sort_keys=True)+'\n')
def authority(N,g,head,v,cut,mandate,offline,unique):
    # Lab admission gate around same-seat resume. No native roster change.
    check(offline and unique,'unproven exclusive custody')
    policy=g['catalog']['continuity']['owners'][v]
    expected=dict(profile='NW05-TEST',seat=v,origin=head['origin'],parent=head,
        validator=g['base']['validators'][v],floor=cut,purpose='exclusive same-seat resume',until=4)
    check(N.canonical(expected)==N.canonical(mandate['body']),'scope mismatch')
    check(head['height']==3 and head['origin']==N.digest('necessity-test-genesis',g),'wrong origin')
    c=N.OpenSSLCrypto()
    check(set(mandate['proof'])==set(N.L.PQ_ONLY_ALGORITHMS)==set(policy['keys']) and policy['threshold']==2,'owner policy')
    for k,p in policy['keys'].items():
        check(c.verify(k,p,mandate['proof'][k],b'NW05/seat/v1\0'+N.canonical(expected)),'owner proof')
