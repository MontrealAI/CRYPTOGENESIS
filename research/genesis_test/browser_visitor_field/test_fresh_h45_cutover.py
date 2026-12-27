import socket,threading,time,unittest
from unittest.mock import patch
from pathlib import Path
from fresh_h45_link import Window,Stream
import fresh_h45_cutover as c


class Cutover(unittest.TestCase):
    def setUp(self):
        self.stop=int(time.time())+5
        self.args=('1'*64,'2'*64,self.stop,'3'*64,c.fingerprint(b'hosted'))
        self.plan=dict(run=self.args[0],stop=dict(at=self.stop),gateway_build=self.args[4])
        window=Window(self.stop,lambda:True)
        self.a,self.b,self.d,self.e=[Stream(s,window) for s in (*socket.socketpair(),*socket.socketpair())]
        for stream in (self.a,self.b,self.d,self.e):
            self.addCleanup(stream.close)

    def trial(self,changed=False,wrong=False):
        result=[]
        def gateway():
            try:
                with patch.object(c,'measured',side_effect=[self.args[4],'0'*64 if changed else self.args[4]]):
                    result.append(c.crossing(self.b,self.d,*self.args[:3],Path('manifest')))
            except ValueError:
                result.append('held')
            finally:
                self.b.close()
                self.d.close()
        with patch.object(Path,'read_bytes',return_value=b'hosted'):
            t=threading.Thread(target=gateway)
            t.start()
            self.a.write(c.frame(*self.args,'compare'))
            self.assertEqual(self.e.read(),c.frame(*self.args,'compare'))
            self.assertEqual(self.e.read(),b'hosted')
            self.e.write(c.frame(*self.args,'open' if wrong else 'accepted'))
            if not wrong:
                self.assertEqual(self.a.read(),c.frame(*self.args,'accepted'))
                self.a.write(c.frame(*self.args,'open'))
            t.join(2)
            self.assertEqual(result,['held' if changed or wrong else self.args[3:]])

    def test_closed_until_open(self):self.trial()
    def test_changed(self):self.trial(changed=True)
    def test_wrong_phase(self):self.trial(wrong=True)
    def test_controller(self):
        self.b.write(c.frame(*self.args,'accepted'))
        cmd=c.exchange(self.a,self.plan,self.args[1],self.args[3])
        self.assertEqual(cmd,c.frame(*self.args,'open'))
        self.assertEqual(self.b.read(),c.frame(*self.args,'compare'))

    def test_native_barrier(self):
        from fresh_h45_provider import H3
        from unittest.mock import Mock
        edge=Mock()
        edge.open_once.return_value=True
        gate=c.Gate(self.a,edge)
        self.b.write(c.frame(*self.args,'accepted'))
        gate.arm(self.plan,self.args[1],self.args[3])
        self.assertEqual(self.b.read(),c.frame(*self.args,'compare'))
        edge.open_once.assert_not_called()
        self.assertTrue(gate.open_once(H3,self.stop))
        self.assertEqual(self.b.read(),c.frame(*self.args,'open'))
        self.assertRaises(ValueError,gate.open_once,H3,self.stop)
        edge.open_once.assert_called_once()
