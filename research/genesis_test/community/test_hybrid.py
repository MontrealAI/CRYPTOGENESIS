"""Disposable one-host TEST exercise, never an enrollment or independent pilot."""
from playwright.sync_api import sync_playwright
from test_edge import servers,packet,save_payment
from types import SimpleNamespace
from volume import cold
import hashlib
import os
from pathlib import Path
import sys
import subprocess
import shutil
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
    balances = dict(fees=0,sponsor=10000,recipient=0)
    keys = {n:wallet.new_keys(c,ledger.PQ_ONLY_ALGORITHMS) for n in (*seats,new,*gov,*balances,'issuer')}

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
        d=Path(tmp)
        other=d/'second-feed'
        other.mkdir()
        shutil.copyfile(out/'profile.json',other/'profile.json')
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
            wallet.write_json(out/f'block-{h}.json',seal['native_block'])
            wallet.write_json(out/'head.json',checkpoint,replace=True)
            for name in (f'{h}.json',f'block-{h}.json',f'seal-{h}.json','head.json'):
                shutil.copyfile(out/name,other/name)
            return duties

        net.start(seats)
        first=finish(pay())
        returning=next(n for n in first if n in ('seat-b','seat-c'))
        back=next(n for n in ('seat-b','seat-c') if n!=returning)
        net.stop(returning)
        d=Path(tmp)
        for name in ('sponsor','issuer'):
            wallet.save_wallet(d/name,keys[name])
        with servers(d,out,Path(os.environ['APP']),sha(codec.canonical(policy('issuer'))),
                     read_only=False,keys=d,daily=2,other_feed=other) as srv, sync_playwright() as pw:
            local,ingress,site,gateway,pins,leaf,leaf2,ctx2,restart=srv
            secondary,alt,restore=srv[0].other
            check(not hasattr(secondary.backend,'keys') and not (d/'payments/faucet').exists(),'sponsor custody')
            event('alternate binding',digest=secondary.backend.pin)
            event('local binding',digest=sha((d/'binding/binding.json').read_bytes()))
            browser=pw.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--ignore-certificate-errors-spki-list='+','.join(pins)])
            def page(fr=False):
                p=browser.new_page(viewport={'width':390 if fr else 1280,'height':844},is_mobile=fr,has_touch=fr)
                p.set_default_timeout(65000)
                p.goto(site+('/fr.html' if fr else '/index.html'))
                print('opening',fr,flush=True)
                p.wait_for_selector('#create:enabled',timeout=45000)
                return p
            def click(p,name):
                print('browser',name,flush=True)
                p.click('#'+name)
                p.wait_for_selector('#refresh:enabled',state='attached')
            def pending(p):
                check(p.is_visible('#retry') and not p.is_visible('#receipt') and p.is_disabled('#send'),'pending')
            offered=[]
            def deliver(tx):
                role=back if local is secondary else 'seat-a'
                response=submit(net.root/role,tx,standard=True)
                check(response['accepted'],'admission')
                print('admitted',tx['body']['kind'],flush=True)
                offered.append(tx)
                return response
            intake=SimpleNamespace(offer=deliver)
            def pump():
                local.backend.pump(intake)
                tx,=offered
                offered.clear()
                return tx
            def flush():
                check(local.backend.pump(intake)['state']=='idle' and not offered,'queue')
            def fund(p):
                click(p,'create')
                code=p.inner_text('#words')
                p.check('#saved')
                p.route('**/proof/*',lambda r:r.abort())
                click(p,'fund')
                pending(p)
                p.unroute('**/proof/*')
                item=pump()
                finish(item,queued=True)
                flush()
                click(p,'retry')
                check(p.inner_text('#balance')=='100 TEST','funded')
                check(p.is_disabled('#fund'),'backup enabled grants')
                event('verified existing grant on alternate without a new quote',height=net.ledger.height)
                return code,item['body']['payload']['account']
            a,b=page(),page(True)
            codeA,alice=fund(a)
            codeB,bob=fund(b)
            addrA,addrB=a.input_value('#address'),b.input_value('#address')
            check(alice!=bob and addrA!=addrB,'distinct')
            event('two browser grants with one seat absent',height=3)
            for wallet_page,code,lang in ((a,codeA,'index'),(b,codeB,'fr')):
                wallet_page.goto(site+'/'+lang+'.html')
                wallet_page.click('#restore')
                wallet_page.fill('#secret',code)
                click(wallet_page,'recover')
                check(wallet_page.inner_text('#balance')=='100 TEST','fresh primary')
            (d/'state/PAUSE_GRANTS').touch()
            for base,cert in ((gateway,leaf),(alt,leaf2)):
                check(codec.loads(packet(base,cert,'/availability')[1])['faucet']=='paused','pause')
                for route in ('/quote','/fund'):
                    check(packet(base,cert,route,method='POST',origin=site,data=b'{}')[0]==503,'grant accepted')
            check(packet(alt,leaf2,'/accounts',method='POST',origin='https://mirror.invalid',data=b'{}')[0]==403,'other origin')
            event('both faucets paused and unbound origin refused',height=3)
            net.stop(back)
            posted=[]
            def lose(r):
                posted.append(r.request.post_data_buffer)
                status,_=packet(gateway,leaf,'/send',method='POST',origin=site,data=posted[0])
                check(status==200,'lost ack acceptance')
                r.abort()
            def send(p,address,amount,left):
                p.fill('#to',address)
                p.fill('#amount',str(amount))
                p.click('#send')
                p.wait_for_selector('#review:visible')
                check(p.inner_text('#target')==address and str(amount+9)+' TEST' in p.inner_text('#total')
                      and str(left)+' TEST' in p.inner_text('#remaining'),'review')
                click(p,'confirm')
                pending(p)
            a.route('**/send',lose)
            send(a,addrB,7,84)
            a.unroute('**/send')
            intent=pump()
            parent=net.ledger.tip
            def held():
                for n in net.members:
                    check(net.status(n,3)['tip']==parent and net.fetch(n,'/certified/4') is None,'no quorum')
            held()
            started=time.monotonic()
            restart()
            with open_journal(d/'v1',StandardNativeLedger(g,c),0,initial.chain_id) as journal, ThreadPoolExecutor(2) as pool:
                for h in (1,2,3):
                    row=journal.poll(tuple(net.members),net.fetch,pool)
                    check(row['verified_height']==h and not journal.quarantined,'journal')
                check(journal.ledger.tip==parent,'prior observer')
            wallet.write_json(d/'queued.json',intent)
            def cli(home,*args):
                return subprocess.check_output(['bash','node',*map(str,args)],cwd=Path(os.environ['OBSERVER']),
                    env=dict(os.environ,OMEGA_HOME=str(home)),text=True,timeout=180)
            active=d/'observer'
            pending_id=submission.transaction_id(intent)
            first_feed=d/'first-feed'
            shutil.copytree(other,first_feed)
            cli(active,'upgrade',d/'v1',sha((d/'v1/certificates.sqlite3').read_bytes()),d/'queued.json',pending_id,
                '--source',first_feed,'--mirror',other,'--profile',wallet_network.profile_pin(profile),
                '--first',sha(codec.canonical(wallet.read_json(out/'1.json'))),
                '--head',sha(codec.canonical(wallet.read_json(out/'head.json'))))
            status=wallet.read_json(active/'status.json')
            check(status['height']==3 and status['watch']==pending_id and status['included'] is None,'migration')
            event('observer upgraded with browser transfer pending',height=3)
            again=pump()
            check(again==intent,'relay retry')
            time.sleep(3)
            held()
            pending(a)
            check(not a.is_visible('#take') and not a.is_visible('#receipt'),'false finality')
            event('no h4 observed with two seats, worker restarted',elapsed_ms=int(1000*(time.monotonic()-started)))
            net.start([back])
            check(old in finish(intent,'before',queued=True),'outgoing')
            flush()
            a.route('**/send',lambda r:(posted.append(r.request.post_data_buffer),r.continue_()))
            a.goto(site+'/fr.html')
            a.click('#restore')
            a.fill('#secret',codeA)
            click(a,'recover')
            pending(a)
            click(a,'retry')
            check(len(posted)==2 and posted[0]==posted[1] and a.inner_text('#balance')=='84 TEST','identical retry')
            check(a.is_visible('#receipt'),'h4')
            original=a.locator('#share').evaluate('a=>a.href')
            check(original.endswith(ids['before']),'share')
            event('browser recovered and retried exact signed bytes',height=4)
            keep=out/'portable'
            keep.mkdir()
            early=save_payment(a,keep/'early')
            check(wallet.read_json(d/'binding/payments.json')['issuer'] is None,'alternate issuer')
            result,wire=packet(alt,leaf2,'/send',method='POST',origin=site,data=posted[0])
            check(result==200 and codec.loads(wire)=={'id':ids['before'],'state':'included'},'cross-gateway retry')
            check(secondary.backend.pool.receipt(ids['before']) is None,'requeued already certified payment')
            # The site survives. Permanently close API A, with a different TLS leaf on B.
            first_feed.rename(d/'disconnected')
            ingress.shutdown()
            ingress.server_close()
            local.backend.lock.close()
            local=secondary
            restart=restore
            gateway=alt
            leaf=leaf2
            click(a,'update')
            check('secours' in a.inner_text('#access') and 'pause' in a.inner_text('#faucet')
                  and a.is_disabled('#fund') and '#4' in a.inner_text('#progress').replace('nº ','#'),'failover')
            event('primary TLS listener closed, same origin, h4 authenticated on alternate',height=4)
            replacement=net.ledger.transaction('replace_validator','governance',dict(incoming=new,outgoing=old,policy=policy(new)))
            item=ledger.envelope(replacement,proof=wallet.sign_message(c,keys[new],ledger.proof_message(replacement)),
                approvals={n:wallet.sign_message(c,keys[n],ledger.tx_message(replacement)) for n in gov[:3]})
            check(old in finish(item,'change'),'old duty')
            check(not net.status(old,5)['active'],'retired')
            net.stop(old)
            net.start([old])
            check(not net.status(old,5)['active'],'restart')
            net.stop(old)
            shutil.move(net.root/old,d/'fenced')
            shutil.copytree(d/'fenced',net.root/old)
            net.start([old])
            check(not net.status(old,5)['active'],'restored old active')
            net.stop(old)
            event('retired seat inactive after restart and cold copy',height=5)
            net.start([new])
            check(net.status(new,5)['sources']['5']=='peer-sync','new catch up')
            click(b,'refresh')
            check(b.inner_text('#balance')=='107 TEST','second balance')
            check('secours' in b.inner_text('#access') and b.is_disabled('#fund'),'alternate wallet')
            posted.clear()
            b.route('**/send',lose)
            send(b,addrA,3,95)
            b.unroute('**/send')
            restart()
            check(len(posted)==1,'automatic resubmission')
            check(new in finish(pump(),'after',queued=True),'entrant duty')
            flush()
            b.route('**/send',lambda r:(posted.append(r.request.post_data_buffer),r.continue_()))
            click(b,'retry')
            check(len(posted)==2 and posted[0]==posted[1],'alternate retry')
            event('alternate delivered h6 and retried identical bytes after lost ACK and restart',height=6)
            check(b.is_visible('#receipt') and b.inner_text('#balance')=='95 TEST','receipt after')
            later=b.locator('#share').evaluate('a=>a.href')
            check(secondary.backend.pool.receipt(ids['after']) is not None,'no alternate submission')
            net.start([returning])
            check(net.status(returning,6)['sources']['6']=='peer-sync','rejoin')
            net.stop(back)
            check(returning in finish(pay()),'returning')
            flush()
            for n in list(net.members):
                net.stop(n)
            net.start([n for n in seats if n!=old]+[new])
            for n in net.members:
                check(net.status(n,7)['tip']==net.ledger.tip,'cold restart')
            event('four active peers cold restarted at same tip',height=7)
            for n in list(net.members):
                net.stop(n)
            cli(active,'sync')
            result=wallet.read_json(active/'status.json')
            check(result['block']==net.ledger.tip and result['included']==4 and result['retired']==[old],'catch-up')
            cold_db=d/'verified.sqlite'
            _,file_sha,_,floor=cli(active,'backup',cold_db).split()
            restored=d/'observer-recovered'
            cli(restored,'restore',cold_db,file_sha,floor,'--source',first_feed,'--mirror',other)
            for label in ('before','change','after'):
                cli(restored,'receipt',ids[label],d/label)
                check((d/label).read_bytes()==(out/(label+'.json')).read_bytes(),'cold observer proof')
            event('node caught up from h3 using only its alternate feed and cold-restored all three proofs',height=7)
            state=d/'payments'
            (state/'PAUSE').touch()
            binding=local.backend.pin
            local.backend.lock.close()
            digest=cold(state,d/'cold',binding,net.ledger.tip,None,True)
            state.rename(d/'original')
            check(cold(d/'cold',state,binding,net.ledger.tip,digest,True)==digest,'cold restore')
            restart()
            event('payments-only volume restored with independent digest',height=7,digest=digest)
            check((state/'PAUSE').exists(),'pause lost')
            for label,link,p in [('before',original,a),('change',site+'/fr.html#'+ids['change'],page(True)),('after',later,page())]:
                p.goto('about:blank')
                p.goto(link)
                p.wait_for_selector('#receipt:visible')
                p.click('#expand')
                check(ids[label] in p.inner_text('#block'),'browser '+label)
                check(packet(gateway,leaf2,'/proof/'+ids[label])==(200,(out/(label+'.json')).read_bytes()),'bytes')
            later_copy=save_payment(a,keep/'later')
            for name in ('trust.json','verify-payment.html'):
                check((early.parent/name).read_bytes()==(later_copy.parent/name).read_bytes(),'trust drift')
            check(early.read_bytes().splitlines()[1]==later_copy.read_bytes().splitlines()[1]==
                  (out/'before.json').read_bytes(),'receipt drift')
            fresh=browser.new_context(offline=True)
            offline=fresh.new_page()
            offline.goto((keep/'early/verify-payment.html').resolve().as_uri())
            for key,f in [('anchor',keep/'early/trust.json'),('proof',later_copy),('original',early)]:
                offline.set_input_files('#'+key,f)
            offline.click('#verify')
            offline.wait_for_selector('#state[data-state=verified]')
            check('Same receipt 4 → 7' in offline.inner_text('#state') and
                  'seat-d → seat-e' in offline.inner_text('#receipt'),'offline continuity')
            fresh.close()
            event('offline h4 and h7 downloads agree, handover checked',height=7)
            recovered=page(True)
            recovered.click('#restore')
            recovered.fill('#secret',codeA)
            recovered.check('#fromOrigin')
            click(recovered,'recover')
            check(recovered.inner_text('#balance')=='87 TEST','fresh browser recovery')
            check((out/'before.json').read_bytes()==early.read_bytes().splitlines()[1],'early receipt drift')
            browser.close()
            event('same receipts after alternate cold restore with primary down',height=7)
            accounts=net.ledger.state['accounts']
            check([accounts[k]['balance'] for k in (alice,bob,'fees','sponsor','recipient')]==[87,95,64,9752,2],'accounting')
            archive.write_archive(out/'history.jsonl',g,[s['native_block'] for s in net.seals])
            wallet.write_json(out/'events.json',dict(scope='one-host TEST',events=marks))
            summary=dict(chain=initial.chain_id,profile=wallet_network.profile_pin(profile),
                         history=sha((out/'history.jsonl').read_bytes()),first=sha(codec.canonical(wallet.read_json(out/'1.json'))),
                         head=sha(codec.canonical(wallet.read_json(out/'head.json'))),returning=returning,outgoing=old,incoming=new,duty_heights=[1,2,7],
                         entrant=sha(codec.canonical(policy(new))+b'\n'),**ids)
            wallet.write_json(out/'pins.json',summary)
            print('PASS ONE HOST',ids,flush=True)

if __name__=='__main__':
    exercise(Path(sys.argv[1]).resolve())
