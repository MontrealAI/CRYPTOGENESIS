"""Disposable one-host TEST exercise, never an enrollment or independent pilot."""
import hashlib
import os
from pathlib import Path
import sys
import subprocess
import shutil
from cryptogenesis.peer_tls import certificate_pin
from qualification.peer_tls_fixture import OBSERVER
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

from cryptogenesis import archive, codec, history, history_renewal, ledger, submission, wallet, wallet_network
from qualification.finality_observer import open_journal
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


def check(condition, name):
    if not condition:
        raise ValueError(name)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def exercise(out):
    os.umask(0o077)
    out.mkdir(mode=0o700)
    c = StandardCrypto()
    seats = ('seat-a','seat-b','seat-c','seat-d')
    new = 'seat-e'
    old = 'seat-d'
    gov = tuple('gov-'+str(i) for i in range(4))
    balances = dict(alice=100,bob=100,fees=0,sponsor=9799,recipient=1)
    keys = {n:wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS) for n in (*seats,new,*gov,*balances)}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    g = ledger.make_genesis({n:dict(balance=b,policy=policy(n)) for n,b in balances.items()},
        {n:policy(n) for n in seats},name='SOVEREIGN NODE isolated TEST',pq_only=True,
        validator_replacement=True,native_rounds=True,sustained_rounds=True,
        governors={n:policy(n) for n in gov},native_asset=dict(symbol='TEST',decimals=0),
        native_fees=dict(collector='fees',transfer=9,registration=14))
    initial = StandardNativeLedger(g,c)
    wp,wk = history_renewal._fixture_policy(initial.chain_id,1,ledger.PQ_ONLY_ALGORITHMS,c)
    profile = dict(schema=wallet_network.PROFILE,chain_id=initial.chain_id,genesis=g,
        witness_policy=wp,witness_pin=history.policy_digest(wp),minimum_height=1)
    wallet.write_json(out/'profile.json',profile)
    marks = []
    ids = {}
    def event(action,**data):
        marks.append(dict(action=action,**data))
        print(marks[-1],flush=True)

    with tempfile.TemporaryDirectory() as tmp, LiveNetwork(Path(tmp)/'roles',initial,
            {n:keys[n] for n in (*seats,new)},tls=True,governed=True) as net:
        def pay(actor='sponsor',to='recipient',amount=1):
            tx = net.ledger.transaction('transfer',actor,dict(to=to,amount=amount))
            return ledger.envelope(tx,wallet.sign_message(c,keys[actor],ledger.tx_message(tx)))

        def offer(item):
            answer = submit(net.root/'seat-a',item,standard=True)
            check(answer['accepted'],'admission '+str(answer))

        def finish(item,label=None,queued=False):
            if not queued:
                offer(item)
            h = net.ledger.height+1
            seal = net.collect(h,tuple(net.members))
            chain = net.ledger
            cert = seal['native_block']['certificate']
            duties = sorted(set(cert) & set(seal['precommits']['signatures']))
            event('certified',height=h,online=sorted(net.members),duties=duties)
            wallet.write_json(out/f'seal-{h}.json',seal)
            now = int(time.time())
            statement = dict(schema=history.STATEMENT,chain_id=chain.chain_id,policy_digest=profile['witness_pin'],
                policy_version=1,height=h,block_id=chain.tip,state_root=chain.state_commitment(),
                issued_at=now,valid_until=now+wp['maximum_age_seconds'])
            checkpoint = history.assemble([history._sign(n,wk[n],statement,wp,c) for n in list(wk)[:wp['witness_threshold']]])
            wallet.write_json(out/f'{h}.json',checkpoint)
            check(seal['native_block']['body']['transactions']==[item],'transaction changed')
            if label:
                ids[label] = submission.transaction_id(item)
                proof = dict(certificate=cert,packet=dict(schema=submission.SETTLEMENT_SCHEMA,
                    id=ids[label],blocks=[seal['native_block']['body']],checkpoint=checkpoint))
                (out/f'{label}.json').write_bytes(codec.canonical(proof))
            return duties

        net.start(seats)
        first = finish(pay())
        returning = next(n for n in first if n in ('seat-b','seat-c'))
        back = next(n for n in ('seat-b','seat-c') if n!=returning)
        net.stop(returning)
        finish(pay())
        net.stop(back)
        intent = pay('alice','bob',7)
        offer(intent)
        start = time.monotonic()
        parent = net.ledger.tip
        def held():
            for n in net.members:
                status = net.status(n,2)
                check(status['height']==2 and status['tip']==parent and net.fetch(n,'/certified/3') is None,
                      'advanced without quorum')
        held()
        with open_journal(out/'observer-v1',StandardNativeLedger(g,c),0,initial.chain_id) as journal, ThreadPoolExecutor(2) as pool:
            for h in (1,2):
                result = journal.poll(tuple(net.members),net.fetch,pool)
                check(result['verified_height']==h and not journal.quarantined,'observer did not sync')
            check(journal.ledger.tip==parent,'old journal')
            wallet.write_json(out/'pending.json',intent)
        directory=Path(tmp)/'read'
        directory.mkdir(mode=0o700)
        credentials=net.transport.credentials[OBSERVER]
        for f,n in [(credentials.ca,'ca.pem'),(credentials.certificate,'observer.pem'),(credentials.key,'observer-key.pem')]:
            shutil.copy(f,directory/n)
        endpoint=net.transport.endpoints['seat-a']
        wallet.write_json(directory/'topology.json',dict(format='cryptogenesis.peer-topology.v1',
            chain_id=initial.chain_id,peers={'seat-a':dict(address=endpoint.address,port=endpoint.port,
            name=endpoint.name,pin=endpoint.pin)},observer_pins=[certificate_pin(credentials.certificate)]))
        shutil.copy(out/'2.json',out/'head.json')
        subprocess.run([sys.executable,'-B',Path(__file__).with_name('measure.py'),out,directory,
            sha((directory/'topology.json').read_bytes())],check=True)
        event('observer journal upgraded with watched payment',height=2)
        again=submit(net.root/'seat-a',intent,standard=True)
        check(again['accepted'] and again['duplicate'],'duplicate retry')
        event('retry recognized',height=2)
        time.sleep(3)
        held()
        event('no successor observed',height=2,online=sorted(net.members),elapsed_ms=int((time.monotonic()-start)*1000))
        net.start([back])
        check(old in finish(intent,'before',queued=True),'outgoing duty')
        replacement = net.ledger.transaction('replace_validator','governance',
            dict(incoming=new,outgoing=old,policy=policy(new)))
        item = ledger.envelope(replacement,proof=wallet.sign_message(c,keys[new],ledger.proof_message(replacement)),
            approvals={n:wallet.sign_message(c,keys[n],ledger.tx_message(replacement)) for n in gov[:3]})
        check(old in finish(item,'change'),'handover duty')
        check(not net.status(old,4)['active'],'retirement')
        net.stop(old)
        net.start([old])
        check(not net.status(old,4)['active'],'retired signer restarted')
        net.stop(old)
        event('retired on restart',height=4)
        cold=Path(tmp)/'fenced'
        shutil.move(net.root/old,cold)
        shutil.copytree(cold,net.root/old)
        net.start([old])
        check(not net.status(old,4)['active'],'retired restored')
        net.stop(old)
        event('retired after cold copy',height=4)
        net.start([new])
        check(net.status(new,4)['sources']['4']=='peer-sync','incoming sync')
        check(new in finish(pay('bob','alice',3),'after'),'incoming duty')
        net.start([returning])
        check(net.status(returning,5)['sources']['5']=='peer-sync','returning sync')
        net.stop(back)
        check(returning in finish(pay()),'returning duty')
        for n in list(net.members):
            net.stop(n)
        net.start([n for n in seats if n!=old]+[new])
        for n in net.members:
            check(net.status(n,6)['tip']==net.ledger.tip,'cold restart')
        event('cold restart',height=6,online=sorted(net.members))
        accounts = net.ledger.state['accounts']
        check([accounts[n]['balance'] for n in ('alice','bob','fees')]==[87,95,45],'accounting')
        archive.write_archive(out/'history.jsonl',g,[s['native_block'] for s in net.seals])
        head = wallet.read_json(out/'6.json')
        wallet.write_json(out/'head.json',head,replace=True)
        wallet.write_json(out/'events.json',dict(scope='one-host TEST',events=marks))
        pins = dict(chain=initial.chain_id,profile=wallet_network.profile_pin(profile),head=sha(codec.canonical(head)),
            history=sha((out/'history.jsonl').read_bytes()),first=sha(codec.canonical(wallet.read_json(out/'1.json'))),
            returning=returning,outgoing=old,incoming=new,duty_heights=[1,2,6],
            entrant=sha(codec.canonical(policy(new))+b'\n'),**ids)
        wallet.write_json(out/'pins.json',pins)
        print('PASS LOCAL TEST',ids,flush=True)


if __name__=='__main__':
    exercise(Path(sys.argv[1]).resolve())
