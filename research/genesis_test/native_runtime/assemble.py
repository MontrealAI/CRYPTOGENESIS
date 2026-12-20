"""Native v3.3.3 Community TEST runtime. Build only from reviewed public sources."""
import hashlib, json, os, shutil, subprocess, sys, tarfile, gzip, zipfile
from pathlib import Path

SOURCE='f1451c5747db481977bc0b1bf2aac89130108ad7'
TREE='aec0f1238818588b9dffd60c5611fb7d378798bd'
ADAPTER='bf264e1505c202a2741acf8bb4a1357f3a539ecf'
PIN='121099f04533e9a85d94d53e8c6f2c4257cddfd2765969e76263be48f21f3b45'
PROFILE='SOVEREIGN Community TEST 00001'
HERE=Path(__file__).resolve().parent

sys.path.insert(0,str(HERE))
from inventory import include, inventory
from notice import collect, NOTICE_SET

def check(ok,msg):
    if not ok: raise ValueError(msg)
def sha(data):
    return hashlib.sha256(data).hexdigest()
def raw(data):
    return json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def file(p,expected):
    check(p.is_file() and not p.is_symlink(),str(p))
    b=p.read_bytes()
    check(sha(b)==expected,'Unexpected bytes '+str(p))
    return b
def joined(s,before,after,block=''):
    check(s.count(before)==1 and s.count(after)==1,before)
    return s[:s.index(before)]+block+s[s.index(after,s.index(before)):]
def transform(port,field,service,guard,worker):
    # Keep the original protocol, ledger, signer locking and recovery. No lab enrollment.
    port=joined(port,'def fresh():','def policy(')
    port=joined(port,'class LabWallet:','class Seat:')
    port=joined(port,'    def __init__(self, name):','    def snapshot(self):')
    port=joined(port,'    def _fresh(self):','def decode_parts(')
    port=port.split('def command(op, *args):')[0]
    # Only v2 seals use the larger native wire limit. The unauthenticated
    # profile can select at most 3 MiB. Replay still checks the chain,
    # policy, previous roster and certificate before reporting a seal hash.
    before='    data["seals"] = [loads(s) for s in parts["seals"]]'
    after='''    expanded = data["genesis"].get("validator_capacity") == ledger.EXPANDED_TEST_PROFILE
    budget = ledger.EXPANDED_TEST_ROUND_BYTES if expanded else ledger.MAX_BYTES
    data["seals"] = [loads(s, max_bytes=budget) for s in parts["seals"]]'''
    check(port.count(before)==1 and port.count('seal=digest(seal)')==1,'seal adapter')
    port=port.replace(before,after).replace('seal=digest(seal)','seal=seal_digest(current,seal)')
    check(port.count('def decode_parts(')==1,'seal digest insertion')
    port=port.replace('def decode_parts(','''def seal_digest(current, seal):
    return hashlib.sha256(canonical(seal, max_bytes=current.round_envelope_budget)).hexdigest()

def decode_parts(''')

    field=field.replace('JOIN native private TEST',PROFILE)
    field=field.replace('def commission(roster):', '''def commission(roster,capacity='valueless-bounded-validator-expansion-v2'):
    if capacity!='valueless-bounded-validator-expansion-v2':
        raise ValueError('TEST capacity')
    if set(roster['sponsor'])!=set(FUNDS) or not all(set(roster[n])=={'vote','govern'} for n in SEATS):
        raise ValueError('Wrong roster scope')''').replace('pq_only=True,validator_replacement=True,','pq_only=True,validator_replacement=True,validator_capacity=capacity,')
    # PROGRAMMABLE is private, TEST-only, and never implicit in the default.
    marker = 'def commission(roster,capacity='
    check(field.count(marker)==1 and field.count('native_asset=dict(symbol="TEST",decimals=0),')==1,'programmable commission insertion')
    field=field.replace(marker, (HERE/'programmable-field.txt').read_text()+'\n'+marker)
    field=field.replace("capacity='valueless-bounded-validator-expansion-v2'):", "capacity='valueless-bounded-validator-expansion-v2',programmable=None):", 1)
    field=field.replace('native_asset=dict(symbol="TEST",decimals=0),','native_asset=dict(symbol="TEST",decimals=0),native_compute=validated_programmable(programmable),',1)
    service=service.replace('len(sys.argv)!=4','len(sys.argv) not in (4,5)').replace('runtime,name,expected=sys.argv[1:]','runtime,name,expected=sys.argv[1:4]').replace('def restore(roster,checkpoint):','def restore(roster,checkpoint,approved):').replace('cfg=commission(roster)','cfg=check_approved(roster,approved)')
    field=joined(field,'    def __init__(self,name):','    def admit(self,item):')
    field=joined(field,'    def attest(self,seal,other=None):','    def accept(self,seal,fragments):')
    field=field.split('    def snapshot(self):')[0]
    service=service[:service.index('def run():')]
    service=joined(service,"    require(digest(checkpoint)==floor,'checkpoint rollback')",
                   '    n=Seat.__new__(Seat)',
                   '    anchor,wkeys,renewed=authenticate_restore(cfg,checkpoint,floor,int(time.time()))\n')
    service+=(HERE/'resume.txt').read_text()
    # Persist a renewed floor only after the original databases and any
    # pending round have passed all checks.
    marker='    return op\ndef digest_text'
    check(service.count(marker)==1,'restore exit')
    service=service.replace(marker,"    if renewed!=floor:\n        wallet.write_json(Path('floor.json'),renewed,replace=True)\n"+marker)
    guard=guard.replace("[*R.glob('*.py'),R/'base.json',R/'tip.json',R/'selection.json',R/'package-lock.json']","[*R.glob('*.py'),R/'selection.json',R/'package-lock.json']")
    guard=guard.replace('disposable TEST only','Community 00001 TEST externally governed')
    # A programmable TEST build measures its bundled dependencies in runtime.json.
    guard_marker="    return dict(scope="
    check(guard.count(guard_marker)==1,'Compute dependency inventory insertion')
    guard=guard.replace(guard_marker, '''    marker=R/'compute-wheel.sha256'
    site=Path(sys.base_prefix)/'lib/python3.12/site-packages'
    require(not marker.is_symlink(), 'linked Compute marker')
    if marker.is_file():
        require(not site.is_symlink() and site.is_dir(), 'Compute site')
        require({p.name for p in site.iterdir()}=={'wasmtime','wasmtime-51.0.0.dist-info'}, 'Compute site roots')
        for p in sorted(site.rglob('*')):
            require(not p.is_symlink() and (p.is_dir() or p.is_file()),'unexpected Compute input')
            require(not p.name.endswith('.pth') and p.name not in {'sitecustomize.py','usercustomize.py'},'unexpected startup hook')
            if p.is_file():
                result['@python/'+p.relative_to(Path(sys.base_prefix)).as_posix()]=sha(p.read_bytes())
        result[marker.name]=sha(marker.read_bytes())
    else:
        require(not site.exists() and not site.is_symlink(),'unmeasured Python site')
'''+guard_marker)
    marker='verify(runtime)\nsys.path.insert'
    check(service.count(marker)==1,'Compute loader insertion')
    service=service.replace(marker,'''verify(runtime)
if 'compute-wheel.sha256' in lock['files']:
    from importlib.metadata import distribution
    site=Path(sys.base_prefix)/'lib/python3.12/site-packages'
    sys.path.append(str(site))
    import wasmtime
    package=distribution('wasmtime')
    require(package.version=='51.0.0' and Path(package.locate_file('')).resolve()==site.resolve()
            and Path(wasmtime.__file__).resolve().is_relative_to(site/'wasmtime'),'wrong Compute package')
sys.path.insert''')
    marker="        if k.startswith('kit/'): require(lock['files'].get(k[4:])==h,'unapproved module')"
    check(service.count(marker)==1,'Compute module measurement insertion')
    service=service.replace(marker,marker+'\n        if k.startswith("python/lib/python3.12/site-packages/"):'+
        '\n            require(lock["files"].get("@"+k)==h,"unapproved Compute module")')
    worker=worker.replace("importScripts('py/pyodide.js','pq.js','journal.js')","importScripts('py/pyodide.js','pq.js')")
    worker=worker.split('let failed=')[0]+(HERE/'receipt-worker.txt').read_text()
    for s in [port,field,service,guard]: compile(s,'adapter','exec')
    check(all(x not in port+field+service for x in ('LabWallet','enroll_role','wallet.new_keys','JOIN native private TEST','wallet.save_wallet','fresh()')),'fixture path')
    return {'web/port.py':port,'web/field.py':field,'service.py':service,'guard.py':guard,'web/worker.js':worker}

def stage_asset_inputs(candidate, original, tool):
    # Additive source-locked SDK inputs, outside the original 770 Python modules.
    for source, name, expected in (
        (original, 'sovereign_compute/contracts/multi_asset.wat',
         '21db0acb89f69fefa8f4c1a0f80e031051b2d4bd4fae448e3b1a9d05826ecbd4'),
        (tool, 'sovereign_compute/community_test_lane.py',
         'df7d00d8bc1d2742e77602d451ca6920ccdf5b2cecb4a4be95b6970e42bef9e3'),
    ):
        payload = file(source / name, expected)
        dest = candidate / 'baseline' / name
        check(not dest.exists() and not dest.is_symlink(), 'asset input overlaps original core')
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(payload)

def build():
    components=Path('components')
    a=Path('adapter/research/genesis_test')
    src=a/'persistent_review/candidate'
    native=a/'join/native'
    reference=json.loads(file(src/'runtime.json',PIN))
    pins=reference['files']
    root=Path('SOVEREIGN-Validator-TEST')
    root.mkdir(mode=0o700)
    c=root/'candidate'
    c.mkdir()
    (c/'web').mkdir()
    (c/'lib').mkdir()
    for n in ('service.py','guard.py','selection.json'):
        (c/n).write_bytes(file(src/n,pins[n]))
    (c/'package-lock.json').write_bytes(file(native/'package-lock.json',pins['package-lock.json']))
    for k,v in pins.items():
        if k.startswith('web/') and k!='web/journal.js':
            dest=c/k
            dest.parent.mkdir(parents=True,exist_ok=True)
            p=native/k if k.startswith('web/py/') or k=='web/pq.js' else components/k[4:]
            dest.write_bytes(file(p,v))
    with zipfile.ZipFile(c/'web/core.zip') as z:
        check(len(z.namelist())==len(set(z.namelist()))==770,'module count')
        check({'baseline/'+p for p in z.namelist()}=={k for k in pins if k.startswith('baseline/')},'module set')
        for p in z.namelist():
            b=file(Path('original')/p,pins['baseline/'+p])
            check(b==z.read(p),p)
            dst=c/'baseline'/p
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(b)
    for name in ['libssl.so.3','libcrypto.so.3','libsodium.so.23']:
        package='libsodium23' if 'sodium' in name else 'libssl3t64'
        source=Path('inputs')/package/'usr/lib/x86_64-linux-gnu'/(name+'.3.0' if 'sodium' in name else name)
        (c/'lib'/name).write_bytes(file(source,pins['lib/'+name]))
    for k,s in transform(*[(c/p).read_text() for p in ['web/port.py','web/field.py','service.py','guard.py','web/worker.js']]).items():
        (c/k).write_text(s)
    py=Path('python')
    file(py/'bin/python3.12',reference['executable'])
    check(sys.version==reference['python'],'Python version')
    # Expand links into regular files, strip build caches, keep upstream licenses.
    for p in sorted(py.rglob('*')):
        if not p.is_file() or not include(p): continue
        check(p.resolve().is_relative_to(py.resolve()),str(p))
        d=root/p
        d.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,d)
    exe=(root/'python/bin/python3.12').resolve()
    exe.chmod(0o755)
    wheel = os.environ.get('SOVEREIGN_TEST_WASMTIME_WHEEL')
    if wheel:
        sys.path.insert(0,str(HERE.parent/'programmable_candidate'))
        from wasmtime_companion import stage, WHEEL_SHA256
        stage(Path(wheel),root/'python/lib/python3.12/site-packages')
        stage_asset_inputs(c, Path('original'), HERE.parents[2])
        (c/'compute-wheel.sha256').write_text(WHEEL_SHA256+'\n')
    subprocess.run([exe,'-ISB',c/'guard.py'],check=True,env={'PATH':'/usr/bin:/bin'})
    runtime=sha((c/'runtime.json').read_bytes())
    shutil.copyfile(HERE/'verify.py',root/'verify.py')
    shutil.copyfile(HERE/'START.md',root/'START.md')
    for n in ['libssl3t64','libsodium23']:
        shutil.copyfile(Path('inputs')/n/'usr/share/doc'/n/'copyright',root/('LICENSE-'+n))
    notices=collect(root)
    dependency_report=inventory(root,Path('inputs/qualification.json'))
    dependency_report['notices']=notices
    if wheel:
        from inventory import COMPUTE_ELF, COMPUTE_LICENSE
        dependency_report['compute']={'version':'51.0.0','wheel_sha256':WHEEL_SHA256,
            'native_library_sha256':sha((root/COMPUTE_ELF).read_bytes()),
            'license_sha256':sha((root/COMPUTE_LICENSE).read_bytes())}
    (root/'DEPENDENCIES.json').write_bytes(raw(dependency_report))
    files={p.relative_to(root).as_posix():sha(p.read_bytes()) for p in sorted(root.rglob('*')) if p.is_file()}
    manifest=dict(schema='sovereign-test-validator/1',scope='offline preflight or external private authority only',activation=False,
        notice_set=NOTICE_SET,dependencies=files['DEPENDENCIES.json'],
        capacity='valueless-bounded-validator-expansion-v2',initial_seats=4,
        profile=PROFILE,source=SOURCE,tree=TREE,modules=770,adapter_source=ADAPTER,
        adapter_reference=PIN,builder=os.environ['RECIPE_TREE'],builder_kind='git-tree',runtime=runtime,files=files,
        core=pins['web/core.zip'],verifier=files['candidate/web/worker.js'],entry=files['candidate/service.py'],
        interpreter=reference['executable'],target='ubuntu-24.04-x86_64-linux-gnu-cp312',genesis=None,authority=None,
        recipe={p.name:sha(p.read_bytes()) for p in sorted(HERE.iterdir()) if p.is_file()})
    (root/'MANIFEST.json').write_bytes(raw(manifest))
    with open('sovereign-validator-TEST.tar.gz','xb') as out, gzip.GzipFile(fileobj=out,filename='',mode='wb',mtime=0,compresslevel=6) as gz, tarfile.open(fileobj=gz,mode='w|',format=tarfile.GNU_FORMAT) as t:
        for p in sorted(root.rglob('*')):
            if not p.is_file(): continue
            info=tarfile.TarInfo(p.as_posix())
            info.mode=0o755 if p.resolve()==exe else 0o644
            info.size=p.stat().st_size
            with p.open('rb') as f: t.addfile(info,f)
    print('manifest',sha(raw(manifest)),'runtime',runtime,'files',len(files),'worker',manifest['verifier'])

if __name__=='__main__':build()
