"""Isolated transport and cutoff tests. No real votes, signing or AWS calls."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import socket,subprocess,time
from fresh_h45_attestation import Controller,STEPS
from fresh_h45_desk import phase,guest_probe
from fresh_h45_external import External,check
from fresh_h45_link import Stream,Window,fingerprint
from fresh_h45_provider import H3,SEATS
from fresh_h45_publication import Publisher,SettlementEdge,receive,parse,encode
from fresh_h45_session import require_room
from test_fresh_h45_publication import fixture


class Interlock(TestCase):
    def test_late_window(self):
        for stage,n in [('renew',3),('cutover',3),('connect',3),('sponsor',2),('admit-4',2),('admit-5',1)]:
            threshold=1200-10-19*4*n
            require_room(1200,lambda:threshold-1,stage)
            for now in (threshold,1169,1189,1200):
                self.assertRaises(TimeoutError,require_room,1200,lambda:now,stage)

    @patch('subprocess.run')
    def test_service_boundary(self,call):
        def run(t):return guest_probe(['private'],'locked',100,iter(t).__next__)
        self.assertRaises(TimeoutError,run,[90])
        call.assert_not_called()
        call.return_value=subprocess.CompletedProcess([],0,b'ok',b'')
        self.assertRaises(TimeoutError,run,[89,90])
        self.assertEqual(call.call_args.kwargs['timeout'],1)
        self.assertEqual(run([40,41]),b'ok')
        call.return_value=subprocess.CompletedProcess([],1,b'private',b'  File "<string>", line 55, in probe\nprivate')
        with self.assertRaisesRegex(RuntimeError,'^H45 locked guest rc=1 line=55 elapsed_ms=1000$'):run([40,41])
        call.side_effect=subprocess.TimeoutExpired('private',1)
        with self.assertRaises(RuntimeError) as e:run([40])
        self.assertIsNone(e.exception.__context__)

    def test_publication_and_independent_observations(self):
        # Test documents only. The OS ownership predicate is isolated from unprivileged CI.
        with TemporaryDirectory() as tmp,patch('fresh_h45_publication.protected'):
            folder=Path(tmp).resolve()
            run='d'*64
            root=folder/run
            (root/'proofs/snapshots').mkdir(parents=True)
            box=root/'mailbox'
            (box/'status').mkdir(parents=True)
            stop=int(time.time())+30
            window=Window(stop,lambda:True)
            def pair():return tuple(Stream(s,window) for s in socket.socketpair())
            tx,rx=pair()
            control,peer=pair()
            observed={}
            plan=dict(run=run,stop=dict(at=stop),approved_from=stop-31,gateway_build=fingerprint(b'build'))
            def read(kind,*args):return observed[kind]
            desk=Controller(plan,None,None,None,1,time.time,None,read,read)
            desk.cursor=0
            for k,v in [('locked','1'*64),('rebuilt','2'*64)]:
                observed[k]=v
                desk.independent(k,run,stop)
            pub=Publisher(tx,run,folder)
            verify=External(control,run,folder,desk.independent)
            page=SimpleNamespace(stop=stop,raw=b'build',initial_assets=None)
            edge=SettlementEdge(page,plan,pub,None,verify,None)
            edge.build=plan['gateway_build']
            def readback():
                for h in (3,4,5):
                    raw=peer.read()
                    m=check(raw,run,stop,h,edge.build)
                    snap=parse((root/'proofs/current.json').read_bytes())['snapshot']
                    self.assertEqual(m['snapshot'],snap)
                    actual=root/'proofs/snapshots'/snap
                    self.assertEqual((actual/'SHA256SUMS').read_bytes(),m['manifest'].encode())
                    self.assertEqual(parse((actual/'pins.json').read_bytes()),m['pins'])
                    observed['https-'+str(h)]=fingerprint(raw)
                    peer.write(fingerprint(raw).encode())
            def see(kind,value):
                observed[kind]=value
                desk.observe(kind,fingerprint(kind.encode()),stop)
            with ThreadPoolExecutor(2) as pool:
                writer=pool.submit(receive,rx,root)
                checker=pool.submit(readback)
                try:
                    for h in (3,4,5):
                        meta,_,data=fixture(h,None)
                        tip=H3 if h==3 else str(h)
                        pins=parse(data['pins.json'])
                        pins['witnessValidUntil']=stop+1
                        pins['walletFloor']['tip']=H3
                        pins['latest']['tip']=tip
                        data['pins.json']=encode(pins)
                        feed=parse(data['feed.json'])
                        feed['entries'][0]['tip']=tip
                        data['feed.json']=encode(feed)
                        manifest=''.join(f'{fingerprint(v)}  {k}\n' for k,v in sorted(data.items())).encode()
                        out=folder/f'proof-{h}'
                        (out/'objects').mkdir(parents=True)
                        for k,v in data.items():(out/k).write_bytes(v)
                        (out/'SHA256SUMS').write_bytes(manifest)
                        info=dict(height=h,snapshot=fingerprint(manifest),activation=False,
                                  readerPins=pins['readerPins'],walletFloor=pins['walletFloor'])
                        if h==3:
                            self.assertEqual(phase(desk)[0],'locked')
                            pub.push(info,None,None,stop)
                            edge.phase='ready'
                            edge.open_once(H3,stop)
                        else:
                            kind,name,mode=('grant','grant-request.json','registration') if h==4 else ('payment','payment.wire.json','payment')
                            (box/name).write_bytes(b'{}')
                            self.assertEqual(edge.read_once(name,stop),b'{}')
                            see(kind,meta['id'])
                            self.assertEqual(phase(desk)[0],mode)
                            receipt=dict(height=h,id=meta['tx'],native=3,witnesses=2,tip=tip,
                                parent_tip=H3 if h==4 else '4',persisted=list(SEATS),balances={'fixture':10000},supply=10000)
                            edge.promote(info,meta['id'],receipt,stop)
                            see('registration-verified' if h==4 else 'receipt-verified',meta['id'])
                            self.assertTrue((box/'status'/(meta['id']+'.json')).is_file())
                    self.assertEqual(tuple(desk.observed),STEPS)
                    self.assertEqual(edge.phase,'complete')
                    self.assertRaises(ValueError,edge.read_once,'payment.wire.json',stop)
                finally:
                    tx.close()
                    control.close()
                    writer.result()
                    checker.result()
                    peer.close()

    def test_exact_owner_journal(self):
        from fresh_h45_terminal import prior_renewal
        from fresh_h45_claims import journal
        with TemporaryDirectory() as tmp:
            stage=Path(tmp).resolve()
            claims=stage/'h45-claims'
            sponsor=stage/'h45-sponsor'
            for d in (claims,sponsor):d.mkdir(mode=0o700)
            run='1'*64
            retained='2'*64
            record=journal(claims,'owner',run,'3'*64)
            record(run,'renew',retained)
            path,=claims.iterdir()
            expected=fingerprint(path.read_bytes())
            self.assertEqual(prior_renewal(stage,expected,retained,'4'*64),run)
            for args in [(expected,retained,run),('4'*64,retained,None),(expected,'4'*64,None)]:
                self.assertRaises(ValueError,prior_renewal,stage,*args)
            (sponsor/'unknown').touch()
            self.assertRaises(ValueError,prior_renewal,stage,expected,retained)
            (sponsor/'unknown').unlink()
            other='6'*64
            journal(claims,'owner',other,'7'*64)(other,'renew',retained)
            second=fingerprint(next(p for p in claims.iterdir() if p!=path).read_bytes())
            pins=(second,expected)
            self.assertEqual(prior_renewal(stage,pins,retained),[run,other])
            for bad in [(expected,), (expected,expected), (expected,'9'*64)]:
                self.assertRaises(ValueError,prior_renewal,stage,bad,retained)
            self.assertRaises(ValueError,prior_renewal,stage,pins,retained,other)
            (sponsor/'unexpected').touch()
            self.assertRaises(ValueError,prior_renewal,stage,pins,retained)
            (sponsor/'unexpected').unlink()
            record(run,'sponsor','5'*64)
            self.assertRaises(ValueError,prior_renewal,stage,pins,retained)
            self.assertRaises(ValueError,prior_renewal,stage,expected,retained)
            self.assertEqual(fingerprint(path.read_bytes()),expected)

    def test_controller_inventory(self):
        from fresh_h45_recovery import interrupted
        from fresh_h45_claims import journal
        from payment_h4_controller import _claim
        with TemporaryDirectory() as tmp:
            folder=Path(tmp).resolve()
            run,authority,final,retained=[c*64 for c in '1234']
            for r in [run,'5'*64,'6'*64]:
                for seat in SEATS:
                    for name in ('source','preview'):
                        _claim(folder,dict(plan=dict(run=r),seat=seat,decision_sha=authority),'fresh-'+name,final)
                if r!='6'*64:
                    journal(folder,'controller',r,authority)(r,'run',authority)
            _claim(folder,dict(plan=dict(run=run),seat=SEATS[0],decision_sha=final),'fresh-active',retained)
            audit=lambda:interrupted(folder,run,authority,final,retained)
            result=audit()
            self.assertFalse(result['activation'])
            self.assertRaises(ValueError,interrupted,folder,run,authority,'7'*64,retained)
            with TemporaryDirectory() as other:
                owner=Path(other).resolve()
                journal(owner,'owner',run,authority)(run,'renew',retained)
                self.assertEqual(result['owner'],fingerprint(next(owner.iterdir()).read_bytes()))
            journal(folder,'controller',run,final)(run,'sponsor','8'*64)
            self.assertRaises(ValueError,audit)

    def test_review_latency_before_and_after_confirmation(self):
        from fresh_h45_session import reviewed_cutover
        from unittest.mock import Mock
        for late in ('review','confirm',None):
            events=[]
            now=[100]
            def step(name):
                events.append(name)
                if late==name:now[0]=1169
            def review(*args):
                step('review')
                return 'prepared'
            edge=Mock()
            edge.arm.side_effect=lambda *a:step('confirm')
            with patch('builtins.print',side_effect=lambda *a,**k:step('display')):
                def go():
                    return reviewed_cutover(1200,lambda:now[0],review,{},{},"1"*64,
                                            lambda:step('window'),edge,"2"*64)
                if late:self.assertRaises(TimeoutError,go)
                else:self.assertEqual(go(),'prepared')
            expected=['review','window']
            if late!='review':expected+=['display','confirm','window']
            self.assertEqual(events,expected)
