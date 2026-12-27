import unittest, tempfile, json, time, os
from pathlib import Path
import operator_service as op

def contender(path, pin, barrier, done, results):
    from unittest.mock import patch
    with patch.object(op.time, 'time', return_value=op.STOP-300):
        service=op.Supervisor(op.LIGHT,path,path,pin)
        try:
            barrier.wait(timeout=20)
            service.tick()
            results.put((service.status(), service.child is not None))
            done.wait(timeout=20)
        finally:
            service.terminate()

class Test(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)
        self.runner=self.p/'runner'
        self.runner.write_text('#!/bin/sh\nexec sleep 60\n')
        self.runner.chmod(0o700)
        self.m=dict(network=op.LIGHT,chain=op.CHAIN,supply=10000,runner='',authority='a'*64,
                    peer_authority='b'*64,floor=op.TIP,stop=op.STOP,cost_until=op.STOP,
                    governance='c'*64,restore='d'*64,mode='TEST')
        from unittest.mock import patch
        clock=patch.object(op.time,'time',return_value=op.STOP-300)
        self.now=clock.start()
        self.addCleanup(clock.stop)
    def service(self):
        self.m['runner']=op.sha(self.runner.read_bytes())
        raw=json.dumps(self.m).encode()
        (self.p/'manifest.json').write_bytes(raw)
        s=op.Supervisor(self.m['network'],self.p,self.p,op.sha(raw))
        self.addCleanup(s.terminate)
        return s
    def test_stop(self):
        s=self.service()
        s.command('launch')
        self.assertEqual(s.status(),'PROCESS_RUNNING')
        s.command('stop')
        t=self.service()
        t.tick()
        self.assertEqual(t.status(),'STOPPED')
        with self.assertRaises(ValueError): t.command('recover')
    def test_stop_file(self):
        s=self.service()
        s.command('launch')
        (self.p/'STOP').symlink_to('absent')
        s.tick()
        self.assertIsNone(s.child)
        self.assertEqual(s.status(),'LOCKED')
    def test_expiry(self):
        s=self.service()
        s.command('launch')
        self.now.return_value=op.STOP
        s.tick()
        self.assertIsNone(s.child)
    def test_tamper(self):
        s=self.service()
        self.runner.write_text('changed')
        self.assertEqual(s.status(),'LOCKED')
    def test_resume(self):
        s=self.service()
        s.command('launch')
        s.terminate()
        t=self.service()
        t.tick()
        self.assertEqual(t.status(),'PROCESS_RUNNING')
    def test_single_resume_across_processes(self):
        from multiprocessing import get_context
        ctx=get_context('spawn')
        supervisor=self.service()
        supervisor.intent.write_text(supervisor.expected)
        barrier, done, results=ctx.Barrier(8), ctx.Event(), ctx.Queue()
        workers=[ctx.Process(target=contender,args=(self.p,supervisor.expected,barrier,done,results))
                 for _ in range(8)]
        try:
            for worker in workers: worker.start()
            states=[results.get(timeout=30) for _ in workers]
            self.assertCountEqual(states,[('PROCESS_RUNNING',True)]+[('BUSY',False)]*7)
            with self.assertRaises(ValueError): supervisor.command('recover')
            self.assertEqual(supervisor.intent.read_text(),supervisor.expected)
        finally:
            done.set()
            for worker in workers:
                if worker.pid is not None:
                    worker.join(timeout=10)
                    if worker.is_alive():
                        worker.terminate()
                        worker.join()
            results.close()
        self.assertTrue(all(w.exitcode==0 for w in workers))
        supervisor.tick()
        self.assertEqual(supervisor.status(),'PROCESS_RUNNING')
    def test_child_keeps_lock_after_parent_descriptor_loss(self):
        owner, peer=self.service(),self.service()
        owner.command('launch')
        owner.release_owner()  # Same descriptor loss as parent exit. Keep the test child reapable.
        self.assertIsNone(owner.child.poll())
        peer.tick()
        self.assertEqual(peer.status(),'BUSY')
        self.assertIsNone(peer.child)
        owner.terminate()
        peer.tick()
        self.assertEqual(peer.status(),'PROCESS_RUNNING')
    def test_other_supervisor_stop_and_hold(self):
        owner, peer=self.service(),self.service()
        owner.command('launch')
        peer.command('stop')
        self.assertEqual(peer.status(),'LOCKED')
        self.assertTrue(owner.stop_requested())
        self.assertEqual(owner.intent.read_text(),owner.expected)
        owner.tick()
        self.assertIsNone(owner.child)
        self.assertTrue((self.p/'STOP').exists())
        for supervisor in (owner,peer,self.service()):
            for command in ('launch','recover'):
                with self.assertRaises(ValueError): supervisor.command(command)
    def test_stop_never_rearms_a_hold(self):
        owner=self.service()
        owner.intent.write_bytes(b'HOLD')
        owner.command('stop')
        self.assertEqual(owner.intent.read_bytes(),b'HOLD')
        self.assertTrue(owner.stop_requested())
        for command in ('launch','recover'):
            with self.assertRaises(ValueError): self.service().command(command)
    def test_state_directory_change_does_not_write_into_replacement(self):
        owner=self.service()
        owner.command('launch')
        other=self.p/'other'
        other.mkdir()
        owner.state=other
        owner.intent=other/'intent'
        owner.intent.write_bytes(b'STOP')
        owner.tick()
        self.assertIsNone(owner.child)
        self.assertEqual(owner.intent.read_bytes(),b'STOP')
    def test_hold(self):
        self.runner.write_text('#!/bin/sh\nexit 78\n')
        s=self.service()
        s.command('launch')
        s.child.wait(timeout=2)
        s.tick()
        self.assertEqual(s.intent.read_bytes(),b'HOLD')
        for a in ['launch','recover']:
            with self.assertRaises(ValueError): s.command(a)
    def test_retry(self):
        self.runner.write_text('#!/bin/sh\nexit 75\n')
        s=self.service()
        s.command('launch')
        for i in range(6):
            s.child.wait(timeout=2)
            s.tick()
            if i<5:
                self.assertEqual(s.status(),'RETRY')
                s.next_check=0
                s.tick()
        self.assertEqual(s.status(),'HOLD')
    def test_reject(self):
        for k,v in [('mode','SOV'),('stop',op.STOP+1),('cost_until',op.STOP-1),('authority','b'*64),('supply',10**9),('floor','e'*64)]:
            old=self.m[k]
            self.m[k]=v
            self.assertEqual(self.service().status(),'LOCKED')
            self.m[k]=old
    def test_other_chain(self):
        self.m.update(network=op.CONSTITUTIONAL,supply=10**9)
        self.assertEqual(self.service().status(),'LOCKED')
        self.m.update(chain='f'*64,floor='e'*64)
        self.assertEqual(self.service().status(),'STOPPED')
    def test_pair(self):
        import pair, shutil
        def group(offset):
            return json.dumps({role:[op.sha(str(i+offset).encode())] for i,role in enumerate(['validator','witness','sponsor','governor'])}).encode()
        for offset in [4,3]:
            groups=[group(0),group(offset)]
            pins=[]
            for i,n in enumerate([op.LIGHT,op.CONSTITUTIONAL]):
                r=self.p/n/'release'
                r.mkdir(parents=True,exist_ok=True)
                shutil.copy(self.runner,r/'runner')
                m=dict(self.m,network=n,authority=op.sha(groups[i]),peer_authority=op.sha(groups[1-i]),runner=op.sha(self.runner.read_bytes()))
                if i: m.update(chain='e'*64,floor='f'*64,supply=10**9)
                raw=json.dumps(m).encode()
                (r/'manifest.json').write_bytes(raw)
                (r/'identities.json').write_bytes(groups[i])
                pins.append(op.sha(raw))
            if offset==4: pair.review(self.p,pins)
            else:
                with self.assertRaises(ValueError): pair.review(self.p,pins)
    def test_http(self):
        import threading, http.client
        s=self.service()
        origin='http://127.0.0.1:8781'
        server=op.make_server(s,op.LIGHT,op.sha(b'x'*32),origin,Path(__file__).parent,('127.0.0.1',0))
        t=threading.Thread(target=server.serve_forever)
        t.start()
        try:
            for path,auth,site,code in [('/',False,origin,200),('/app.js',False,origin,200),('/launch',False,origin,403),('/launch',True,'https://example.invalid',403),('/launch',True,origin,200),('/stop',True,origin,200)]:
                c=http.client.HTTPConnection(*server.server_address,timeout=3)
                c.request('GET' if path in ('/','/app.js') else 'POST',path,headers={'Host':origin[7:],'Origin':site,'Authorization':'Bearer '+('x'*32 if auth else '')})
                r=c.getresponse()
                r.read()
                c.close()
                self.assertEqual(r.status,code)
            self.assertEqual(s.status(),'STOPPED')
        finally:
            server.shutdown()
            t.join()
            server.server_close()
