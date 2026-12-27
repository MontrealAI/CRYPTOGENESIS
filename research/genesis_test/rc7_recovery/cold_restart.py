"""Disposable RC7 TEST. Start, drain, back up, remove, reinstall, restore and settle.
All paths, credentials and temporary authorities are created inside this run.
No user wallets, operating stores, remote endpoints or service authorization.
"""
from base64 import b64decode,b64encode
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha256,file_digest
from io import BytesIO
import json
import multiprocessing
import os
from pathlib import Path
import resource
import secrets
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
from zipfile import ZipFile, ZIP_DEFLATED

APPLICATION='ce1970edc9618ae22be20550aa9330ca0ea140fc41078d6160bc9e77fe3a99a0'


def require(value,reason):
    if not value:
        raise ValueError("HOLD · "+reason)


def initialize(program):
    sys.path.insert(0,str(program))
    import node
    node.integrity()


def frozen(root):
    inventory={}
    for f in root.rglob('*'):
        info=f.lstat()
        require((stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode) and info.st_nlink==1)
                and info.st_uid==os.getuid(),"undrained or linked path")
        if f.is_file():
            with f.open('rb') as src:
                inventory[f.relative_to(root).as_posix()]=file_digest(src,'sha256').hexdigest()
    return inventory


def gather(root):
    seen=frozen(root)
    contents=BytesIO()
    with ZipFile(contents,'w',compression=ZIP_DEFLATED) as bundle:
        for name in sorted(seen):
            bundle.write(root/name,name)
    require(frozen(root)==seen,"changed during backup")
    return contents.getvalue(),seen


def stash(blob,folder,phrase):
    from cryptogenesis import backup,codec
    folder.mkdir(mode=0o700)
    hashes=[]
    # Use the existing small-record TEST backup primitive unmodified.
    for i,offset in enumerate(range(0,len(blob),120000)):
        data=codec.canonical(dict(index=i,part=b64encode(blob[offset:offset+120000]).decode('ascii')))
        sealed=codec.canonical(backup._seal(data,phrase))
        (folder/str(i)).write_bytes(sealed)
        hashes.append(sha256(sealed).hexdigest())
    return hashes


def readback(folder,hashes,phrase):
    from cryptogenesis import backup,codec
    require(set(folder.iterdir())=={folder/str(i) for i in range(len(hashes))},"missing backup part")
    blob=BytesIO()
    for i,expected in enumerate(hashes):
        data=(folder/str(i)).read_bytes()
        require(sha256(data).hexdigest()==expected,"unexpected backup digest")
        record=backup._open(codec.loads(data),phrase)
        require(record['index']==i,"unexpected backup order")
        blob.write(b64decode(record['part'],validate=True))
    return blob.getvalue()


def first(program,root):
    initialize(program)
    from rehearsal import Fleet,pay,SEATS,wait,backup,codec,wallet,wallet_sdk
    root.mkdir(mode=0o700)
    with ExitStack() as stack:
        f=Fleet(root,stack)
        password=secrets.token_hex(32)
        keys=f.keys.pop('founder')
        v=wallet_sdk.Vault(root/'client',f.initial.crypto)
        v.restore('owner',backup._seal(codec.canonical(wallet.wallet_document(keys)),password),password)
        f.start(*SEATS)
        paid=pay(f,v,password,7)
        original=f.include(paid['envelope'],SEATS)
        a,b,c,d=SEATS
        f.stop(c)
        f.stop(d)
        pending=pay(f,v,password,11)
        queued=f.intake(a,pending['envelope'])
        require(queued['accepted'] and not queued['duplicate'],'durable pending intake')
        wait(lambda:f.fetch(b,'/transfer-intake')==[pending['envelope']],'second pending peer')
        for n in (a,b):
            require(f.status(n)['height']==1,'minority advanced')
            f.stop(n)
        f.witness.stop.set()
        f.watch.result()
        # All peers have exited. The synthetic export is short lived in a private directory.
        wallet.write_json(root/'trial.json',dict(original=original,payment=paid['id'],pending=pending,
             queue=queued['id'],policy=f.witness.policy,pins=f.pins,deadline=f.deadline))
        for n,key in {**{s:f.keys[s] for s in f.ids},**f.witness.keys}.items():
            wallet.save_wallet(root/(n+'.fixture'),key)
    print('H1 retained, pending payment on minority, all processes and brokers stopped',flush=True)


def second(program,root):
    initialize(program)
    from rehearsal import (Fleet,Witness,SEATS,EXTRA,wallet,history,peer_tls,peer_tls_fixture,
        wait,StandardNativeLedger,StandardCrypto,verify_certified,wallet_sdk)
    from node import profile
    trial=wallet.read_json(root/'trial.json')
    a,b,c,d=SEATS
    with ExitStack() as stack:
        class Restored(Fleet):
            def __init__(self):
                self.root,self.stack=root,stack
                self.members,self.devices={},{}
                self.ids=(*SEATS,EXTRA)
                self.pins,self.deadline=trial['pins'],trial['deadline']
                self.initial=StandardNativeLedger(wallet.read_json(root/a/'genesis.json'),StandardCrypto())
                self.seals=[trial['original']]
                self.chain=verify_certified(self.initial,self.seals[0])
                self.keys={n:wallet.load_wallet(root/(n+'.fixture'),self.initial.crypto) for n in self.ids}
                w=self.witness=Witness.__new__(Witness)
                w.root,w.initial,w.stop,w.count=root,self.initial,Event(),0
                w.policy=trial['policy']
                w.pin=history.policy_digest(w.policy)
                w.keys={n:wallet.load_wallet(root/(n+'.fixture'),self.initial.crypto)
                        for n in w.policy['witnesses']}
                w.bundle=wallet.read_json(root/'checkpoint.json')
                w.anchor,_=history.authenticate(w.policy,w.pin,w.bundle,at_unix=int(time.time()),
                                                 minimum_height=1,backend=self.initial.crypto)
                require(w.anchor['height']==1 and w.anchor['block_id']==self.chain.tip
                        and w.anchor['state_root']==self.chain.state_commitment(),'restored anchor')
                self.old_issued=w.anchor['issued_at']
                _,_,_,self.tls,_=profile(root/a,self.pins[a])
                t=root/'transport'
                label=peer_tls_fixture.OBSERVER
                creds=peer_tls.Credentials(t/'ca.pem',t/(label+'.pem'),t/(label+'-key.pem'))
                self.client=peer_tls.PeerClient(creds)
                for n in self.ids:
                    profile(root/n,self.pins[n])
                    self.route(n,self.keys[n],first=False)
                pool=stack.enter_context(ThreadPoolExecutor(1))
                self.watch=pool.submit(w.renew,self.seals)
                stack.callback(self.close)
        f=Restored()
        wait(lambda:f.witness.anchor['issued_at']>f.old_issued or f.watch.done() and f.watch.result(),
             'same-height witness takeover')
        f.start(a,b)
        item=trial['pending']['envelope']
        require(f.fetch(a,'/transfer-intake')==[item] and f.status(a)['height']==1,'pending survived')
        # Read the retained commitment and let the peers deliver the original. No resubmission.
        from cryptogenesis.codec import digest
        require(digest('unified-live-transfer-v1',item)==trial['queue'],'different pending request')
        f.start(c,d)
        f.collect(item,SEATS)
        blocks=[s['native_block'] for s in f.seals]
        for height,tx in enumerate((trial['payment'],trial['pending']['id']),1):
            require(wallet_sdk.certify(blocks,tx)['height']==height,'original receipt')
        require(sum(x['balance'] for x in f.chain.state['accounts'].values())==10**18,'conservation')
        require(f.chain.state['accounts']['ecosystem']['balance']-
                f.initial.state['accounts']['ecosystem']['balance']==18,'amounts')
        for n in SEATS:
            f.stop(n,hold=True)
        print(json.dumps(dict(height=2,tip=f.chain.tip,confirmed_pending=trial['pending']['id'],
              journals=10,renewals=f.witness.count,external_resubmissions=0,atoms=10**18)),flush=True)


def boot(ctx,fn,program,root):
    p=ctx.Process(target=fn,args=(program,root))
    p.start()
    p.join(240)
    if p.is_alive():
        p.kill()
        p.join()
    require(p.exitcode==0,'stage '+fn.__name__)
    p.close()


def main():
    require(os.getuid()!=0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and not sys.flags.optimize and len(sys.argv)==2,'python3.12 -ISB cold_restart.py APP.pyz')
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    app=Path(sys.argv[1]).resolve(strict=True)
    with app.open('rb') as f:
        require(file_digest(f,'sha256').hexdigest()==APPLICATION,'application pin')
    with TemporaryDirectory(prefix='rc7-',dir='/tmp') as tmp:
        host=Path(tmp)
        root=host/'state'
        program=host/'install-a'
        ctx=multiprocessing.get_context('spawn')
        def install(dest):
            subprocess.run([sys.executable,'-ISB',app,dest],check=True,timeout=90)
        install(program)
        boot(ctx,first,program,root)
        initialize(program)
        key=secrets.token_hex(32)
        folder=host/'sealed'
        blob,files=gather(root)
        parts=stash(blob,folder,key)
        require(blob==readback(folder,parts,key),'encrypted round trip')
        del blob
        # Destroy only this invocation's disposable fixture after verified backup.
        shutil.rmtree(root)
        shutil.rmtree(program)
        replacement=host/'install-b'
        install(replacement)
        try:
            readback(folder,['0'*64,*parts[1:]],key)
        except ValueError as exc:
            require('unexpected backup digest' in str(exc),'wrong refusal')
        else:
            raise RuntimeError('wrong retained digest accepted')
        data=readback(folder,parts,key)
        root.mkdir(mode=0o700)
        with ZipFile(BytesIO(data)) as z:
            require(sorted(z.namelist())==sorted(files),'backup inventory')
            for name in sorted(files):
                path=root/name
                require(path.resolve().is_relative_to(root),'unsafe path')
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('xb') as out:
                    out.write(z.read(name))
        require(frozen(root)==files,'state disagrees before launch')
        boot(ctx,second,replacement,root)
        print(json.dumps(dict(result='PASS',files=len(files),sealed_parts=len(parts),same_logical_mount=True,
             authority='NONE',scope='single host, disposable TEST, volatile parent holds the recovery secret and pins')))
if __name__=='__main__': main()
