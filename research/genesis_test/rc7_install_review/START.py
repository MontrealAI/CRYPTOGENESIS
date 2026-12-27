"""SOVEREIGN Ω · unsigned TEST. Authenticate the distribution before running this guide."""
from pathlib import Path
import argparse,hashlib,json,os,resource,shutil,socket,subprocess,sys,tempfile,zipfile

BASE=Path(__file__).resolve().parent
APP=BASE/'SOVEREIGN-Validator-8.8.8rc7-Linux-TEST.pyz'
PIN='ce1970edc9618ae22be20550aa9330ca0ea140fc41078d6160bc9e77fe3a99a0'
ANCHOR='b13e7c7f83259f708ce3610183421c56e8f6289c7954c59d02e6fe594f6232a3'
HOSTED=BASE/'evidence/hosted'
COMPUTE=BASE/'evidence/compute'
PY=sys.executable

def need(ok,reason):
    if not ok: raise SystemExit('HOLD · EN ATTENTE · '+reason)

def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def check():
    entries=[]
    for f in sorted(BASE.rglob('*'),key=lambda p:p.as_posix()):
        need(not f.is_symlink() and (f.is_file() or f.is_dir()),'unexpected entry')
        if f.is_file() and f!=BASE/'SHA256SUMS':
            entries.append(sha(f)+'  '+f.relative_to(BASE).as_posix()+'\n')
    need(''.join(entries)==(BASE/'SHA256SUMS').read_text(),'inventory · inventaire')
    need(sha(APP)==PIN and sha(HOSTED/'public/anchor.json')==ANCHOR,'wrong application or proof')
    print('PASS · Inventory, executable and witness pin / Inventaire, application et témoin',flush=True)

def call(*args,capture=False,python=PY,flags='-ISB'):
    result=subprocess.run([python,flags,*args],check=True,timeout=750,stdout=subprocess.PIPE if capture else None)
    if capture: return json.loads(result.stdout)

def rebuild(work):
    with zipfile.ZipFile(APP) as package, package.open('kubo.tar.gz') as src,(work/'kubo.tar.gz').open('xb') as out:
        shutil.copyfileobj(src,out)
    call(BASE/'source/rc7_validator/build.py',BASE/'source/SOVEREIGN-TEST-RC7-Pair.zip',work/'kubo.tar.gz',work/APP.name)
    need(sha(work/APP.name)==PIN,'rebuild')
    print('PASS · Byte-identical rebuild / Reconstruction identique')

def history(app,output):
    output.mkdir(mode=0o700)
    actual=call(app/'node.py','observer',HOSTED/'public',ANCHOR,'--restore',output/'keyless',capture=True)
    expected=json.loads((HOSTED/'acceptance.json').read_bytes())['ipfs']
    need(actual==expected['cold'] and actual['signing'] is False,'historical replay')
    recovered=call(app/'node.py','replicate',HOSTED/'public',ANCHOR,output/'public',capture=True)
    need(recovered=={k:v for k,v in expected.items() if k!='cold'},'private IPFS readback')
    print(json.dumps(dict(verified=actual,private_ipfs=recovered),sort_keys=True),flush=True)

def evolution(work,app,fresh):
    runtime=app/'runtime'
    archive=BASE/'evidence/constitution/evolved'
    check22=call(app/'liability_drill.py','--runtime',runtime,'--verify',archive,
                  '--pins-sha256','1a4d394f8da79b7631a38cbbd92eac2515c8bc81a840b0266bb80ec86ff14ee9',capture=True)
    need(check22['result']=='PASS' and check22['financial_activation'] is False,'constitutional replay')
    print('PASS · 22 blocks / 22 blocs',flush=True)
    call(app/'interrupt.py',runtime,archive/'settled','10ce48ecf7226d3033c2b5b80df388f8bbf529c0baa70460dd61a609c497d8f6')
    py=work/'venv/bin/python'
    call('-m','venv',work/'venv',flags='-IB')
    call('-m','pip','--isolated','--disable-pip-version-check','install','--no-deps','--no-index','--require-hashes',
         '--find-links',COMPUTE,'-r',BASE/'source/constitutional_testnet/compute-linux-amd64.txt',python=py,flags='-IB')
    script=COMPUTE/'succession.py'
    report=call(script,runtime,'verify',COMPUTE/'public',COMPUTE/'pins.json',
        '3f5d854933dd86fe95deeba8f56cfdc7329bed5dd9f4a4ccc053f4fddcbf036a',python=py,flags='-IB',capture=True)
    need(report==json.loads((COMPUTE/'verified.json').read_bytes()),'Compute replay differs')
    print(json.dumps(report,sort_keys=True),flush=True)
    if fresh:
        pins=call(script,runtime,'issue',work/'fresh',python=py,flags='-IB',capture=True)
        pin=work/'fresh.json'
        pin.write_text(json.dumps(pins,sort_keys=True))
        call(script,runtime,'verify',work/'fresh',pin,sha(pin),python=py,flags='-IB')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['check','rebuild','install','rehearse','recover','wallet-test','signers',
                                       'partition','negative','cold-restart','upgrades','fresh-upgrades'])
    parser.add_argument('--dest',type=Path,default=Path.home()/'omega-rc7-validator')
    parser.add_argument('--output',type=Path)
    a=parser.parse_args()
    if a.output is None:
        a.output=Path.home()/('omega-rc7-cold' if a.mode=='recover' else 'omega-rc7-public')
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize,'python3.12 -ISB START.py')
    need(os.geteuid()!=0 and sys.platform=='linux' and os.uname().machine=='x86_64' and sys.version_info[:2]==(3,12),
         'Linux x86-64, non-root CPython 3.12')
    check()
    if a.mode=='check': return
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        if a.mode=='rebuild': return rebuild(work)
        app=a.dest
        need(app.is_absolute() and app.resolve()==app and not app.is_relative_to(BASE),'absolute private destination outside ZIP')
        if a.mode in ('rehearse','recover'):
            need(a.output.is_absolute() and not os.path.lexists(a.output) and a.output.parent.is_dir()
                 and not a.output.is_relative_to(BASE) and not a.output.is_relative_to(app)
                 and a.output.resolve()==a.output,'new separate proof directory')
        if a.mode in ('rehearse','cold-restart'):
            try:
                with socket.socket(socket.AF_UNIX) as sock: sock.bind(str(work/'probe'))
            except OSError:
                raise SystemExit('HOLD · Unix sockets unavailable. Use a supported host. / Sockets Unix indisponibles.')
        if a.mode=='cold-restart':
            return call(BASE/'source/rc7_recovery/cold_restart.py',APP)
        if a.mode in ('install','rehearse'):
            need(not os.path.lexists(app),'destination already exists · destination déjà utilisée')
            call(APP,app)
            if a.mode=='install': return
        else:
            need(app.is_dir() and (app/'node.py').is_file(),'install first · installer en premier')
            with zipfile.ZipFile(APP) as z:
                need(sha(app/'node.py')==hashlib.sha256(z.read('node.py')).hexdigest() and
                     sha(app/'inputs.json')==hashlib.sha256(z.read('inputs.json')).hexdigest() and
                     sha(app/'inventory.json')=='e1347251784c8e2f8629f75dc99d2520c7a7b864faa810821fa4e41ee5f50fbc',
                     'wrong installation or replaced inventory')
            call(app/'node.py','doctor')
        if a.mode=='rehearse': call(app/'node.py','qualify','--proof',a.output)
        if a.mode in ('wallet-test','rehearse'): call(app/'wallet_roundtrip.py')
        if a.mode=='recover': history(app,a.output)
        if a.mode in ('signers','partition','negative'): call(BASE/'controls/checks.py',app,a.mode)
        if a.mode in ('upgrades','fresh-upgrades'): evolution(work,app,a.mode=='fresh-upgrades')
    print('PASS · Local TEST only. Public launch on HOLD. / Essai local. Lancement en attente.')
if __name__=='__main__': main()
