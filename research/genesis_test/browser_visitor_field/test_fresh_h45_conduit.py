from unittest import TestCase
import socket,time,threading
from fresh_h45_conduit import Pipe,Stream,forward
from fresh_h45_link import Window


class Conduit(TestCase):
    def setUp(self):
        w=Window(int(time.time())+5,lambda:True)
        a,b,c,d=(*socket.socketpair(),*socket.socketpair())
        self.mac=Stream(a,w)
        self.pipe=Pipe(b.makefile('rb',0),b.makefile('wb',0),w)
        self.edge,self.service=Stream(c,w),Stream(d,w)
        for s in (a,b,c,d,self.pipe):
            self.addCleanup(s.close)

    def test_duplex(self):
        errors=[]
        def bridge():
            try:forward(self.pipe,self.service)
            except Exception as err:errors.append(type(err))
        t=threading.Thread(target=bridge)
        t.start()
        for phase in (b'locked',b'renew',b'compare',b'https3',b'sponsor',b'register',b'https4',b'payment',b'https5'):
            self.mac.write(phase)
            self.assertEqual(self.edge.read(),phase)
            self.edge.write(phase+b'-reply')
            self.assertEqual(self.mac.read(),phase+b'-reply')
            if phase==b'compare':
                self.mac.write(b'open')
                self.assertEqual(self.edge.read(),b'open')
        t.join(1)
        self.assertFalse(t.is_alive())
        self.assertFalse(errors)

    def test_overflow(self):
        self.mac.write(b'x'*1025)
        self.assertRaises(ValueError,self.pipe.read,1024)
