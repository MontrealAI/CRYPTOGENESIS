"""Disposable Linux CI only. No host configuration, external listener or persistent key material."""
import argparse
from contextlib import ExitStack
import hashlib
import http.client
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time

from cryptogenesis import codec, custody, history, history_renewal, ledger, submission, wallet, wallet_sdk, wallet_network
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.sovereign_key_recovery.reference import candidate_account_id
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger

HERE = Path(__file__).resolve().parent
PY = sys.executable
NODE, PUBLISH, WORK, EDGE = 24101,24102,24103,24104
PAY, ALT = 24105,24106
ROLES = tuple('validator-'+str(i) for i in range(4))
SITE = 'https://wallet.invalid'
C = StandardCrypto()


def require(cond,why):
    if not cond:
        raise RuntimeError(why)


def digest(item):
    return hashlib.sha256(codec.canonical(item)).hexdigest()


def share(path, value):
    wallet.write_json(path,value,replace=True)
    path.chmod(0o644)


def wait(fn):
    deadline = time.monotonic()+100
    while time.monotonic()<deadline:
        try:
            got = fn()
            if got:
                return got
        except (OSError,http.client.HTTPException):
            pass
        time.sleep(.15)
    raise TimeoutError(str(fn))


def peers(d):
    from cryptogenesis import crypto
    root = d/'roles'
    initial = StandardNativeLedger(wallet.read_json(d/'profile.json')['genesis'],C)
    keys = {n:wallet.load_wallet(d/'private'/n,C) for n in ROLES}
    with LiveNetwork(root,initial,keys,tls=True) as net:
        net.start(ROLES)
        require(submit(root/ROLES[0],wallet.read_json(d/'bootstrap.json'),standard=True)['accepted'],'bootstrap')
        for h in range(1,4):
            seal = net.collect(h,ROLES)
            share(d/f'seal-{h}.json',seal)
        wait(lambda:(d/'finish').exists())


def isolate(uid):
    return dict(user=uid,group=uid,extra_groups=[],env={'PATH':os.environ['PATH'],'LANG':'C.UTF-8','HOME':'/nonexistent'})


def credential(path,uid):
    os.chown(path,uid,uid)
    path.chmod(0o600)


def certificate(d,owner=EDGE):
    def run(*cmd):
        subprocess.run(['openssl',*cmd],cwd=d,check=True,stderr=subprocess.DEVNULL)
    run('req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256','-nodes','-days','1',
        '-subj','/CN=TEST CI root','-keyout','ca.key','-out','ca.pem')
    run('req','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256','-nodes','-subj','/CN=127.0.0.1',
        '-keyout','edge.key','-out','edge.csr')
    (d/'ext').write_text('subjectAltName=IP:127.0.0.1\nextendedKeyUsage=serverAuth\n')
    run('x509','-req','-in','edge.csr','-CA','ca.pem','-CAkey','ca.key','-CAcreateserial','-days','1',
        '-out','edge.pem','-extfile','ext')
    for name in ('edge.key','edge.pem'):
        credential(d/name,owner)


def setup(d):
    gov = tuple('gov-'+str(i) for i in range(4))
    accounts = ('recipient','sponsor','fees')
    keys = {n:wallet.new_keys(C,ledger.PQ_ONLY_ALGORITHMS) for n in (*ROLES,*gov,*accounts,'issuer','applicant')}
    def policy(n):
        return ledger.make_policy(keys[n].values())
    genesis = ledger.make_genesis({n:dict(policy=policy(n),balance=10000 if n=='sponsor' else 0) for n in accounts},
        {n:policy(n) for n in ROLES},name='TEST Linux integration only',pq_only=True,
        validator_replacement=True,native_rounds=True,sustained_rounds=True,
        governors={n:policy(n) for n in gov},native_asset=dict(symbol='TEST',decimals=0),
        native_fees=dict(collector='fees',transfer=9,registration=14))
    chain = StandardNativeLedger(genesis,C)
    wp,wk = history_renewal._fixture_policy(chain.chain_id,1,ledger.PQ_ONLY_ALGORITHMS,C)
    profile = dict(schema=wallet_network.PROFILE,chain_id=chain.chain_id,genesis=genesis,
                   witness_policy=wp,witness_pin=history.policy_digest(wp),minimum_height=1)
    share(d/'profile.json',profile)
    tx = chain.transaction('transfer','sponsor',{'to':'recipient','amount':1})
    share(d/'bootstrap.json',ledger.envelope(tx,wallet.sign_message(C,keys['sponsor'],ledger.tx_message(tx))))
    return chain,wp,wk,profile,keys,digest(policy('issuer'))


def exercise(d, js, stack):
    from qualification.unified_network import verify_certified
    def directory(name,uid,gid=None,mode=0o700):
        path = d/name
        path.mkdir()
        os.chown(path,uid,gid or uid)
        path.chmod(mode)
        return path
    d.chmod(0o711)
    node = directory('node',NODE,mode=0o711)
    directory('node/private',NODE)
    directory('post',PUBLISH,WORK,0o2750)
    home = directory('work',WORK)
    directory('bridge',NODE,WORK,0o2710)
    directory('ipc',WORK,EDGE,0o2710)
    raw = directory('raw',PUBLISH,mode=0o711)
    chain,wp,wk,profile,keys,issuer = setup(d)
    for n in (*ROLES,'sponsor','issuer'):
        role = NODE if n in ROLES else WORK
        f = (node/'private' if role==NODE else home)/n
        wallet.save_wallet(f,keys[n])
        credential(f,role)
    for name in ('profile.json','bootstrap.json'):
        shutil.copy(d/name,node/name)
    share(raw/'profile.json',profile)
    public_js = d/'app.js'
    shutil.copyfile(js,public_js)
    public_js.chmod(0o644)
    checker = d/'checker-template.html'
    shutil.copyfile(Path(js).with_name(checker.name),checker)
    checker.chmod(0o644)
    def stop(proc):
        if proc.poll() is None:
            proc.terminate()
            proc.wait(12)
    def launch(uid,*cmd,**kw):
        proc = subprocess.Popen([PY,'-IB',*cmd],cwd='/',**isolate(uid),**kw)
        stack.callback(stop,proc)
        return proc
    def run(uid,*cmd):
        return subprocess.check_output([PY,'-IB',*cmd],cwd='/',**isolate(uid),timeout=120).decode().strip()
    network = launch(NODE,HERE/'test_linux.py','--peers',node)
    def observe(h,renew=False):
        nonlocal chain
        def ready():
            require(network.poll() is None,'peer process stopped')
            return (node/f'seal-{h}.json').exists()
        wait(ready)
        seal = wallet.read_json(node/f'seal-{h}.json')
        if not renew:
            chain = verify_certified(chain,seal)
        share(raw/f'seal-{h}.json',seal)
        t = int(time.time())
        statement = dict(schema=history.STATEMENT,chain_id=chain.chain_id,policy_digest=profile['witness_pin'],
                         policy_version=1,height=h,block_id=chain.tip,state_root=chain.state_commitment(),
                         issued_at=t,valid_until=t+(20 if h==3 and not renew else 3600))
        cp = history.assemble([history._sign(n,wk[n],statement,wp,C) for n in list(wk)[:2]])
        if not renew:
            share(raw/f'{h}.json',cp)
        share(raw/'head.json',cp)
        cmd = (HERE/'publish.py',raw,wallet_network.profile_pin(profile),digest(wallet.read_json(raw/'1.json')),digest(cp))
        print(run(PUBLISH,*cmd,'--feed',d/'post'),flush=True)
        return cmd
    observe(1)
    listener = stack.enter_context(socket.create_server(('127.0.0.1',0)))
    port = listener.getsockname()[1]
    gateway = f'https://127.0.0.1:{port}'
    second = stack.enter_context(socket.create_server(('127.0.0.1',0)))
    port2 = second.getsockname()[1]
    bind = home/'binding'
    pin = run(WORK,HERE/'worker.py','bind','--feed',d/'post','--js',public_js,'--out',bind,
        '--site',SITE,'--gateway',gateway,'--alternate',f'https://127.0.0.1:{port2}','--profile-pin',wallet_network.profile_pin(profile),
        '--anchor-sha256',digest(wallet.read_json(raw/'1.json')),'--issuer-sha256',issuer,'--grants-per-day','30')
    pin,other = pin.splitlines()
    label,pin2 = other.split()
    require(label=='payments-only','missing binding')
    conf = d/'binding.json'
    shutil.copyfile(bind/'binding.json',conf)
    conf.chmod(0o644)
    print('CI-only binding',pin,flush=True)
    certificate(d)
    common = ('--feed',d/'post','--binding',conf,'--binding-sha256',pin,'--keys',home,'--state',home/'state')
    run(WORK,HERE/'worker.py','init',*common)
    intake,channel = d/'bridge/intake', d/'ipc/worker'
    launch(NODE,'-m','qualification.intake_bridge','--role-directory',node/'roles'/ROLES[0],
           '--socket',intake,'--relay-uid',str(WORK))
    wait(lambda:intake.is_socket())
    def start():
        channel.unlink(missing_ok=True)
        service = launch(WORK,HERE/'worker.py','serve',*common,'--socket',channel,
                         '--intake',intake,'--edge-uid',str(EDGE),'--intake-uid',str(NODE))
        wait(lambda:channel.is_socket())
        return service
    service = start()
    front = launch(EDGE,HERE/'test_linux.py','--activate',str(listener.fileno()),'--binding',conf,'--binding-sha256',pin,
           '--cert',d/'edge.pem','--key',d/'edge.key','--worker',channel,'--worker-uid',str(WORK),
           pass_fds=(listener.fileno(),))
    for uid,private in ((EDGE,home/'sponsor'),(EDGE,intake),(WORK,node/'private'/ROLES[0]),(PUBLISH,home/'issuer')):
        require(run(uid,'-c','import os,sys; print(os.access(sys.argv[1],os.R_OK))',private)=='False','UID isolation')
    ctx = ssl.create_default_context(cafile=str(d/'ca.pem'))
    def api(route,data=None):
        conn = http.client.HTTPSConnection('127.0.0.1',port,timeout=20,context=ctx)
        try:
            conn.connect()
            require(conn.sock.version() in ('TLSv1.2','TLSv1.3'),'TLS')
            conn.request('POST' if data else 'GET',route,body=codec.canonical(data) if data else None,
                         headers={'Origin':SITE,'Content-Type':'application/json'})
            response = conn.getresponse()
            body = response.read()
            require(response.status==200,(route,response.status))
            return codec.loads(body)
        finally:
            conn.close()
    wait(lambda:api('/head'))
    require(api('/round/1') == dict(seal=wallet.read_json(raw/'seal-1.json'),
                                    checkpoint=wallet.read_json(raw/'1.json')), 'observer round')
    account = candidate_account_id(chain.chain_id,keys['applicant'])
    card = wallet_sdk.receive_card(chain.chain_id,account,ledger.make_policy(keys['applicant'].values()))
    request = api('/quote',dict(card=card))['request']
    approval = custody.inspect_request(chain,request)['request_id']
    proofs = [wallet_sdk._fragment(chain,request,approval,k,'proof') for k in keys['applicant'].values()]
    funded = api('/fund',dict(card=card,request=request,proofs=proofs))
    observe(2)
    require(api('/proof/'+funded['id'])['packet']['id']==funded['id'],'funding')
    tx = chain.transaction('transfer',account,dict(to='recipient',amount=7))
    signed = ledger.envelope(tx,wallet.sign_message(C,keys['applicant'],ledger.tx_message(tx)))
    txid = submission.transaction_id(signed)
    api('/send',signed)
    replay = observe(3)
    proof = api('/proof/'+txid)
    require(proof['packet']['id']==txid,'settlement')
    old = wallet.read_json(raw/'3.json')['statement']
    time.sleep(max(0,old['valid_until']+1-time.time()))
    try:
        api('/proof/'+txid)
    except RuntimeError as e:
        require(e.args[0][1]==503,'expired service status')
    else:
        raise RuntimeError('expired proof was served')
    replay = observe(3,renew=True)
    require(api('/proof/'+txid)==proof,'freshness renewal changed receipt')
    print('PASS real elapsed expiry, service unavailable, renewed same tip and original proof',flush=True)
    (home/'state/PAUSE').touch()
    credential(home/'state/PAUSE',WORK)
    time.sleep(2)
    stop(service)
    backup = home/'cold'
    cold = run(WORK,HERE/'volume.py','backup',home/'state',backup,pin,chain.tip)
    shutil.move(home/'state',home/'fenced')
    restored = run(WORK,HERE/'volume.py','restore',backup,home/'state',pin,chain.tip,'--expected',cold)
    require(cold==restored,'cold digest')
    resumed = start()
    require(api('/send',signed)['id']==txid and api('/proof/'+txid)==proof,'restore or duplicate')
    require(chain.state['accounts'][account]['balance']==84 and chain.state['accounts']['fees']['balance']==32
            and chain.state['accounts']['recipient']['balance']==8,'settlement')
    require(chain.tip in run(PUBLISH,*replay),'signer-free replay')
    # Stop both primary processes before activating a separate, sponsorless API.
    stop(front)
    listener.close()
    stop(resumed)
    other = directory('standby',PAY)
    directory('post2',PUBLISH,PAY,0o2750)
    directory('bridge2',NODE,PAY,0o2710)
    directory('ipc2',PAY,ALT,0o2710)
    certs = directory('cert2',ALT,mode=0o711)
    certificate(certs,ALT)
    conf2 = d/'payments.json'
    shutil.copyfile(bind/'payments.json',conf2)
    conf2.chmod(0o644)
    run(PUBLISH,*replay,'--feed',d/'post2')
    common2 = ('--feed',d/'post2','--binding',conf2,'--binding-sha256',pin2,'--state',other/'state')
    run(PAY,HERE/'worker.py','init',*common2)
    bridge2,channel2 = d/'bridge2/intake', d/'ipc2/worker'
    launch(NODE,'-m','qualification.intake_bridge','--role-directory',node/'roles'/ROLES[1],
           '--socket',bridge2,'--relay-uid',str(PAY))
    wait(lambda:bridge2.is_socket())
    launch(PAY,HERE/'worker.py','serve',*common2,'--socket',channel2,
           '--intake',bridge2,'--edge-uid',str(ALT),'--intake-uid',str(NODE))
    wait(lambda:channel2.is_socket())
    launch(ALT,HERE/'test_linux.py','--activate',str(second.fileno()),'--binding',conf2,'--binding-sha256',pin2,
           '--cert',certs/'edge.pem','--key',certs/'edge.key','--worker',channel2,'--worker-uid',str(PAY),
           pass_fds=(second.fileno(),))
    port,ctx = port2,ssl.create_default_context(cafile=str(certs/'ca.pem'))
    wait(lambda:api('/head'))
    require(api('/round/3')['seal']==wallet.read_json(raw/'seal-3.json'), 'standby observer round')
    require(api('/availability')['faucet']=='paused' and not (other/'state/faucet').exists(),'extra writer')
    require(api('/send',signed)['id']==txid and api('/proof/'+txid)==proof,'alternate retry')
    for uid in (PAY,ALT):
        for name in ('issuer','sponsor'):
            require(run(uid,'-c','import os,sys; print(os.access(sys.argv[1],os.R_OK))',home/name)=='False','custody')
    for route in ('/quote','/fund'):
        try:
            api(route,dict(card=card))
        except RuntimeError as e:
            require(e.args[0]==(route,503),'alternate grant status')
        else:
            raise RuntimeError('unexpected grant service')
    print('PASS primary stopped, independent UIDs, alternate intake, original bytes and grants paused',flush=True)
    public = Path('/tmp/ci-wallet-evidence')
    public.mkdir()
    for name in ('profile.json','head.json','1.json','2.json','3.json','seal-1.json','seal-2.json','seal-3.json'):
        shutil.copyfile(raw/name,public/name)
    (public/'receipt.json').write_bytes(codec.canonical(proof))
    (public/'pins.txt').write_text(' '.join(replay[2:])+'\n')
    files = sorted(public.iterdir())
    (public/'SHA256SUMS').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.name+'\n' for f in files))
    print('Evidence manifest SHA-256',hashlib.sha256((public/'SHA256SUMS').read_bytes()).hexdigest())
    (node/'finish').touch()
    require(network.wait(30)==0,'peer stop')
    print('PASS six Linux UIDs, private Unix sockets, activated TLS, native rounds, witness feed, cold restore, identical retry',txid)


if __name__=='__main__':
    if sys.argv[1]=='--activate':
        fd = int(sys.argv[2])
        os.dup2(fd,3,inheritable=True)
        os.set_inheritable(3,True)
        os.environ.update(LISTEN_FDS='1',LISTEN_PID=str(os.getpid()))
        os.execv(PY,[PY,'-IB',str(HERE/'edge.py'),*sys.argv[3:]])
    elif sys.argv[1]=='--peers':
        peers(Path(sys.argv[2]))
    else:
        require(os.geteuid()==0 and os.environ.get('GITHUB_ACTIONS')=='true' and
                os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted','use only the isolated hosted CI container')
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            exercise(Path(tmp),Path(sys.argv[1]),stack)
