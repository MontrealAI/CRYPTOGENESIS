"""Run against a disposable copy of Wallet r10's pinned one-host TEST exercise.

Generate the combined driver offline. Keep original evidence and all kit files
unchanged. Only test bindings, temporary CA roots and loopback ports are used.
No physical machines, public hostname, human, cellular or reboot claims.
"""
from pathlib import Path
from hashlib import sha256
import sys

WALLET_TEST='c6125bbae36ee996fceb81674d8e120dff41f3088da5d6df2e4787a81e5f1c1d'

START="""
            # Stop the primary gateway and one of four active validators together.
            net.stop(returning)
            ingress.shutdown()
            ingress.server_close()
            local.backend.lock.close()
            local=secondary
            restart=restore
            primary=gateway
            gateway=alt
            leaf=leaf2
            for p in (a,b):
                click(p,'refresh')
                check(p.evaluate('location.origin')==site,'origin moved')
            event('one seat and primary API down, wallet origin retained',height=3)
            # A non-resolving lab peer and a separately served relay. Never ship this roster.
            roster=dict(schema='omega-observer-test-v1',chain=initial.chain_id,
                profile=wallet_network.profile_pin(profile),first=sha(codec.canonical(wallet.read_json(out/'1.json'))),
                floor_height=3,floor_sha256=sha(codec.canonical(wallet.read_json(out/'3.json'))),
                decision=sha(b'loopback fixture only'),expires=int(time.time())+2400,
                paths=[dict(origin=primary.replace('127.0.0.1','localhost'),kind='peer',operator=sha(b'fixture A')),
                       dict(origin=alt,kind='relay',operator=sha(b'fixture B'))])
            config=d/'test-only.json'
            config.write_bytes(codec.canonical(roster))
            kit=Path(os.environ['OBSERVER']).resolve()
            from zipfile import ZipFile
            subprocess.run([kit/'env/bin/python','-IB',kit/'pack.py',kit/'wheels',d/'join.zip',
                            '--network',config,'--network-sha256',sha(config.read_bytes())],check=True)
            def run(info,*args):
                inst,env,state=info
                return subprocess.check_output(['bash','node',*map(str,args)],cwd=inst,env=env,text=True,timeout=150)
            observers=[]
            for j,lang in enumerate(('en-CA','fr-CA')):
                inst=d/('blank-'+lang)
                with ZipFile(d/'join.zip') as z:
                    z.extractall(inst)
                state=inst/'obs'
                env=dict(os.environ,HOME=str(inst),OMEGA_HOME=str(state),SSL_CERT_FILE=str(leaf2))
                info=(inst,env,state)
                run(info,'install')
                check(not state.exists(),'unexpected saved state')
                script='import sys;sys.path.insert(0,".");import dashboard;dashboard.serve(None,lambda u:print(u,flush=True))'
                console=subprocess.Popen(['env/bin/python','-IB','-c',script],cwd=inst,env=env,
                                         stdout=subprocess.PIPE,text=True)
                try:
                    panel=browser.new_page(locale=lang,viewport={'width':390 if j else 1280,'height':840})
                    panel.goto(console.stdout.readline().strip())
                    panel.wait_for_selector('#join:visible')
                    check(panel.inner_text('#join')==('Rejoindre le réseau TEST' if j else 'Join TESTnet'),'language')
                    panel.click('#join')
                    panel.wait_for_selector('#stop:visible',timeout=120000)
                    panel.close()
                    status=wallet.read_json(state/'status.json')
                    check(status['checkpoint']==roster['floor_sha256'] and status['signing'] is False
                          and status['feeds']=={'1':'unavailable','2':'selected'},'wrong h3')
                    check('"writer": true' in run(info,'status'),'browser closed')
                    event('clean join via alternate '+lang,height=3,checkpoint=status['checkpoint'])
                    observers.append(info)
                finally:
                    console.terminate()
                    console.wait()
                run(info,'stop')
                run(info,'start')
                check(wallet.read_json(state/'status.json')['height']==3,'restart')
                run(info,'stop')
"""
STOP="""
            for info in observers:
                run(info,'start')
                run(info,'stop')
                inst,env,state=info
                st=wallet.read_json(state/'status.json')
                check(st['height']==7 and st['block']==net.ledger.tip and st['retired']==[old],'observer mismatch')
                for label in ('before','change','after'):
                    run(info,'receipt',ids[label],inst/label)
                    check((inst/label).read_bytes()==(out/(label+'.json')).read_bytes(),'receipt drift')
                event('observer h7, 3 exact inclusions, no signer',height=7,checkpoint=st['checkpoint'])
"""
HALT="""
            net.stop('seat-a')
            frozen=net.ledger.tip
            tx=pump()
            time.sleep(3)
            for name in net.members:
                check(net.status(name,5)['tip']==frozen and net.fetch(name,'/certified/6') is None,'no quorum')
            pending(b)
            check(not b.is_visible('#take') and not b.is_visible('#receipt'),'false finality')
            event('two seats, payment remains pending',height=5)
            net.start(['seat-a'])
            check(new in finish(tx,'after',queued=True),'entrant duty')
"""


GUIDE="""
            # Standby opts in locally. Nothing here is supplied through HTTP.
            standby=net.root/new
            def guide(phase):
                info=observers[0]
                inst,env,state=info
                run(info,'start')
                script=('import sys;from pathlib import Path;sys.path.insert(0,".");'
                        'import dashboard;dashboard.serve(None,lambda u:print(u,flush=True),Path(sys.argv[1]))')
                session=subprocess.Popen(['env/bin/python','-IB','-c',script,str(standby)],cwd=inst,
                                         env=env,stdout=subprocess.PIPE,text=True)
                try:
                    p=browser.new_page(locale='en-CA',viewport={'width':360,'height':840})
                    p.set_default_timeout(120000)
                    p.goto(session.stdout.readline().strip())
                    p.click('#move-label')
                    if phase=='prepare':
                        p.click('#prepare')
                        p.get_by_text('Prepared · #4',exact=True).wait_for()
                    else:
                        p.click('#inspect')
                        if phase=='prove':
                            p.wait_for_selector('#prove:visible')
                            check('seat-d → seat-e' in p.inner_text('#evidence') and
                                  sha((standby/'proposal.json').read_bytes()) in p.inner_text('#evidence'),'request')
                            p.click('#prove')
                            p.get_by_text('Submit only the public possession',exact=False).wait_for()
                        else:
                            p.get_by_text('Authorized by the prior roster · #5',exact=True).wait_for()
                            p.get_by_text('First certified vote · #6',exact=True).wait_for()
                            check(sha(codec.canonical(entrant)) in p.inner_text('#evidence'),'policy drift')
                    check(p.evaluate('document.body.scrollWidth<=innerWidth'),'move layout')
                    p.close()
                finally:
                    session.terminate()
                    session.wait()
                    run(info,'stop')
            guide('prepare')
            entrant=wallet.read_json(standby/'policy-public.json')
            replacement=net.ledger.transaction('replace_validator','governance',dict(incoming=new,outgoing=old,policy=entrant))
            approvals={n:wallet.sign_message(c,keys[n],ledger.tx_message(replacement)) for n in gov[:3]}
            wallet.write_json(standby/'proposal.json',dict(body=replacement,approvals=approvals))
            guide('prove')
            pin=sha((standby/'proposal.json').read_bytes())
            proof=wallet.read_json(standby/('possession-'+pin+'.json'))['proof']
            item=ledger.envelope(replacement,proof=proof,approvals=approvals)
            event('fresh standby and guided proof confirmed',height=4)
"""

def build(path):
    source=path.read_bytes()
    if sha256(source).hexdigest()!=WALLET_TEST:
        raise ValueError('unreviewed wallet fixture')
    text=source.decode().replace('        net.stop(returning)\n','')
    text=text.replace('two browser grants with one seat absent','two browser grants with four seats')
    text=text.replace('            net.stop(back)\n            posted=[]',START+'            posted=[]')
    i=text.index('            parent=net.ledger.tip')
    j=text.index("            check(old in finish(intent",i)
    text=text[:i]+text[j:]
    i=text.index("            check(secondary.backend.pool.receipt(ids['before'])")
    j=text.index("            click(a,'update')",i)
    text=text[:i]+text[j:]
    text=text.replace("            check(new in finish(pump(),'after',queued=True),'entrant duty')",HALT)
    i=text.index("            cli(active,'sync')")
    j=text.index("            state=d/'payments'",i)
    text=text[:i]+STOP+text[j:]
    text=text.replace('def exercise(out):', """class FreshNetwork(LiveNetwork):
    def stage_wallet(self,name,version,keys):
        if name!='seat-e':
            super().stage_wallet(name,version,keys)


def exercise(out):""")
    text=text.replace(' LiveNetwork(Path(tmp)', ' FreshNetwork(Path(tmp)')
    text=text.replace('(*seats,new,*gov', '(*seats,*gov').replace('{n:keys[n] for n in (*seats,new)}',
        '{**{n:keys[n] for n in seats},new:None}')
    i=text.index('            replacement=net.ledger.transaction')
    j=text.index('            check(old in finish(item',i)
    text=text[:i]+GUIDE+text[j:]
    text=text.replace('policy(new)','entrant').replace('            for info in observers:',
        "            guide('counted')\n            event('dashboard verified incoming duty after restart',height=6)\n            for info in observers:")
    return text.replace('duty_heights=[1,2,7]','duty_heights=[1,4,7]')

if __name__=='__main__':
    with Path(sys.argv[2]).open('x') as f:
        f.write(build(Path(sys.argv[1])))
