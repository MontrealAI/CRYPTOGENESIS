"""Ubuntu local entry for the prepared stage. Run only via the measured shell.
No owner paths, key material or witness decisions are read from the network.
"""
import getpass,hashlib,json,os,re,signal,sys,tempfile,time,warnings,zipfile
from pathlib import Path

PINS={'owner-transport/fresh_h45_cutover.py': '0194f07b67959d2afcf4f8cce9206bd52a287fded8efc297d5cf4db9740d263f',
      'owner-transport/fresh_h45_exchange.py': '6e96091d1775baecd050f07610aca89a0316180e0533566a3519a458ecc8d74e',
      'owner-transport/fresh_h45_handoff.py': 'c74b0501560e6d24fd883d71bc62fdef6b6d4211251b77e998cb895a7f12cd41',
      'owner-transport/fresh_h45_link.py': '6b30a288c8bada52c1a6fb605f2db5c1dec926fae9cf195e9ce64c6fc5b5f738',
      'owner-transport/fresh_h45_rebind.py': 'd2707cb27f7b537f9f2de06217072a64dc5ca6b3012273b4f0866322fe774491',
      'owner-transport/fresh_h45_reconstruct.py': '838d6fc8f3ce99bb625ce6f42fa1a192f42a4e9db4abc4ce04b57f7ec2767ab1',
      'owner-transport/fresh_h45_relay.py': '8979bb334ac7a614771bf54004b25617b17a632c549bd006f4183cd9041b56a8',
      'owner-transport/payment_boot_delivery.py': 'd2cc0b1a12074021db3536a5e8099cda8b182997034566a985822a11581a8ca9',
      'settlement-verifier-v1/fresh_h45_attended.py': 'bf76158d9f58f7dd2d65660592be89ecadf76b6352febd6203a6665efbaf60ef',
      'settlement-verifier-v1/fresh_h45_cutover.py': '556e098dbaee97512657b1430f1a6e7720589003e24a74ef965fd9bc5410eb8b',
      'settlement-verifier-v1/fresh_h45_external.py': 'f301fb8c924ca3b8ebcd36fe7ee86cd41fd080ee6931eea04da602aa7b458924',
      'settlement-verifier-v1/fresh_h45_frames.py': '46ea4661861d235c74094b23e55820120f09ec26b3743da10f1e8c6c7143ab03',
      'settlement-verifier-v1/fresh_h45_https_readback.py': '2169ff92e2fdcce0913ba45048e05e1f0a442e87b997848eff961dc7a5384659',
      'settlement-verifier-v1/fresh_h45_locked_exchange.py': '4f4cd9edd11e0f326f4058366ad819a5776c114ea02a16fb405cb2e47a55913d',
      'settlement-verifier-v1/fresh_h45_publication.py': '48b49e2db2327472fa3920d21d18fc83a53bd9ce54c689a0baa8a3046337a008',
      'settlement-verifier-v1/fresh_h45_reconstruct.py': '6f173465c8d6cb66f259e7c860029d83e1016971eb0fa18e098735ae35626c0b',
      'settlement-verifier-v1/fresh_h45_relay.py': '2638aa1e81dfc0a01ddf99ebd431568a1044d9be2a13ccf7da18332ad19b9cbb'}

def need(ok):
    if not ok:raise ValueError('owner hold')

def measure(stage):
    def check(path,expected):
        need(path.resolve(strict=True)==path and path.is_file() and
             hashlib.sha256(path.read_bytes()).hexdigest()==expected)
    check(stage/'PREPARED.json','805b1d406218a6942cdbed3f0e86bbbe6c89c0ffaefb42a5ecdbacb14071d56d')
    prepared=json.loads((stage/'PREPARED.json').read_bytes())
    check(stage/'H4-Owner-Proof.zip',prepared['proof'])
    check(stage/'SOURCE.sha256',prepared['source'])
    inventory=dict(PINS)
    for line in (stage/'SOURCE.sha256').read_text().splitlines():
        h,name=line.split('  ')
        inventory[name]=h
    for name,h in inventory.items():check(stage/name,h)
    for name in ('source','owner-transport','settlement-verifier-v1'):
        folder=stage/name
        need({str(f.relative_to(stage)) for f in folder.rglob('*') if not f.is_dir()}==
             {p for p in inventory if p.startswith(name+'/')})
        need(not any(f.is_symlink() for f in folder.rglob('*')))
    sys.path[:0]=[str(stage/n) for n in ('SOVEREIGN-Validator-TEST/candidate/baseline',
                   'settlement-verifier-v1','source','owner-transport')]
    from cryptogenesis.crypto import OpenSSLCrypto
    from h3_payment_readback import certified_funded_floor
    from fresh_h45_receipts import check_floor
    from fresh_h45_provider import H3,GENESIS
    backend=OpenSSLCrypto()
    with zipfile.ZipFile(stage/'H4-Owner-Proof.zip') as z:
        pins=json.loads(z.read('proof-pins.json'))
        need(pins['genesis']==GENESIS and pins['h3_tip']==H3==prepared['floor'])
        funded=certified_funded_floor(z.read('public-profile.json'),
            [z.read(f'seal-{i}.json') for i in (1,2,3)],z.read('retained-witnessed-3.json'),pins,backend)
    check_floor(funded)
    return funded,backend

def prior_renewal(stage,expected,retained,new_run=None):
    """Match independently pinned renewal-only journals. Never consume or clear it."""
    from owner_local_h4 import private,read
    from fresh_h45_provider import H3,pin
    from cryptogenesis.codec import canonical
    claims=private(stage/'h45-claims')
    sponsor=private(stage/'h45-sponsor')
    supplied = (expected,) if isinstance(expected, str) else expected
    need(type(supplied) is tuple and len(supplied) in (1, 2) and
         all(pin(v) for v in supplied) and len(set(supplied)) == len(supplied))
    need(not any(sponsor.iterdir()) and pin(retained))
    files = list(claims.iterdir())
    need(len(files) == len(supplied))
    old_runs = set()
    matched = set()
    for path in files:
        need(not path.is_symlink() and path.is_file() and 0 < path.stat().st_size <= 2048 and path.lstat().st_nlink == 1 and path.name.startswith('fresh-owner-renew-'))
        old = path.name.removeprefix('fresh-owner-renew-').removesuffix('.claim')
        need(pin(old) and old != new_run and old not in old_runs)
        need(path.name == 'fresh-owner-renew-' + old + '.claim')
        raw = read(path,2048)
        tag = hashlib.sha256(raw).hexdigest()
        need(tag in supplied and tag not in matched)
        doc = json.loads(raw)
        need(pin(doc['decision']) and raw == canonical(dict(
            role='owner',phase='renew',run=old,decision=doc['decision'],
            floor=H3,reference=retained))+bytes([10]))
        old_runs.add(old)
        matched.add(tag)
    need(set(files) == set(claims.iterdir()) and not any(sponsor.iterdir()))
    return old if len(files) == 1 else sorted(old_runs)


def ready_paths(home,stage,read,expected,previous=None):
    import stat
    # A run marker alone is not sponsorship. Never clear any journal.
    claims=stage/'h45-claims'
    sponsor=stage/'h45-sponsor'
    need(not claims.is_symlink() and not sponsor.is_symlink())
    if previous is None:
        need((not claims.exists() or not any(claims.iterdir())) and
             (not sponsor.exists() or not any(sponsor.iterdir())))
    else:
        prior_renewal(stage,*previous)
    sources=[]
    vaults=[]
    for root,dirs,files in os.walk(home,followlinks=False):
        for name in files:
            if name!='community-00001-private-test-vault.gpg' and not name.endswith('.py'):
                continue
            p=Path(root)/name
            try:
                s=p.lstat()
                if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid():continue
                if name.endswith('.py'):
                    if 0<s.st_size<=131072:
                        with open(p,'rb',opener=lambda n,f:os.open(n,f|os.O_NOFOLLOW|os.O_NONBLOCK)) as f:
                            if hashlib.sha256(f.read(131073)).hexdigest()==expected:sources.append(p)
                elif s.st_nlink==1 and not s.st_mode&0o077 and 0<s.st_size<=524288:
                    vaults.append(p)
            except OSError:continue
    if len(sources)!=1 or len(vaults)!=1:
        print('Local source and vault candidate counts',len(sources),len(vaults))
        raise ValueError('ambiguous or missing owner paths')
    source,vault=sources[0],vaults[0]
    need(all(p.is_absolute() and p.resolve(strict=True)==p for p in (source,vault)))
    read(source,131072,expected,private_mode=False)
    return source,vault,vault.lstat()

def authorize(tick):
    import termios
    termios.tcflush(sys.stdin.fileno(),termios.TCIFLUSH)
    while True:
        tick()
        answer=input('Type RENEW to authorize this verified session or STOP to cancel > ')
        if answer=='':continue
        need(answer=='RENEW')
        tick()
        return

def run():
    stage=Path.cwd()
    need(len(sys.argv)==1 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    funded,backend=measure(stage)
    from fresh_h45_attended import isolation
    from fresh_h45_attestation import attended,fingerprint,parse,pin
    from owner_local_h4 import read,UNLOCK_SOURCE,private
    isolation()
    private(stage)
    warnings.simplefilter('error',getpass.GetPassWarning)
    def ask(label):
        value=input(label+' > ').strip()
        need(pin(value))
        return value
    import pwd
    print('Checking local paths and journals. No vault contents read.')
    from fresh_h45_provider import digest
    # This recovery entry is only for the interrupted renewal. A missing
    # claim cannot be treated as an unused owner installation.
    claims=private(stage/'h45-claims')
    count=len(list(claims.iterdir()))
    need(count in (1,2) and not any(private(stage/'h45-sponsor').iterdir()))
    pins=tuple(ask('Independent reconciled renewal journal SHA256') for _ in range(count))
    previous=(pins,digest(funded['retained']))
    source,vault,stamp=ready_paths(Path(pwd.getpwuid(os.getuid()).pw_dir),stage,read,UNLOCK_SOURCE,previous)
    print('Local paths checked. Vault locked. Paste each descriptor line once, then wait.')
    if count==2:
        funded['expected_checkpoint']=ask('Independent retained H3 checkpoint SHA256')
    expected=ask('Independent controller descriptor SHA256')
    raw=input('Private controller descriptor JSON > ').encode('ascii')
    need(fingerprint(raw)==expected)
    stop=parse(raw)['stop']
    left=stop-time.time()
    need(0<left<=3600)
    def tick(*_):
        if os.path.lexists(stage/'STOP') or time.time()>=stop or time.monotonic()>=deadline:
            raise InterruptedError
    deadline=time.monotonic()+left
    signal.signal(signal.SIGALRM,tick)
    signal.setitimer(signal.ITIMER_REAL,.5,.5)
    def unlock():
        isolation()
        tick()
        prior_renewal(stage,*previous,new_run=parse(raw)['run'])
        print('Original H3. Renew witnesses. One distinct 100 TEST registration + 14 fee at nonce 1.')
        print('One 7 TEST payment to alice + 9 fee. Never enter a recovery code.')
        authorize(tick)
        now=vault.lstat()
        need(os.path.samestat(stamp,now) and stamp.st_ctime_ns==now.st_ctime_ns)
        code=read(source,131072,UNLOCK_SOURCE,private_mode=False)
        ns=dict(__name__='measured_local_unlock_only',__file__=str(source))
        exec(compile(code,str(source),'exec'),ns)
        tick()
        with tempfile.TemporaryDirectory(dir=stage) as gp:
            result=ns['unlock'](read(vault,524288),Path(gp))
        tick()
        return result
    def entry():
        code=getpass.getpass('43 characters after PRIVATE only (hidden, not SHA256) > ')
        need(re.fullmatch('[A-Za-z0-9_-]{43}',code))
        return code
    attended(raw,expected,stage=stage,funded=funded,backend=backend,local_unlock=unlock,
        confirm_rebuild=lambda *_:ask('Independent Mac rebuilt decision'),
        observe=lambda kind,_:ask('Browser '+kind+' ID'),entry=entry)
    print('Owner exchange closed. Check controller receipts and shutdown independently.')

if __name__=='__main__':
    try:run()
    except BaseException:raise SystemExit('H45 HOLD. Preserve journals and reconcile before any retry.')
