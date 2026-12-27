import socket,time,threading
from unittest import TestCase
from unittest.mock import patch
from fresh_h45_sdk_pipe import Observer,respond,digest,Window,Stream,encode


class Boundary(TestCase):
    def test_private_read(self):
        stop=int(time.time())+60
        cfg=dict(expires=stop,operator='test',hosts={})
        pin=digest(cfg)
        challenge='1'*64
        reply=dict(configuration=pin,challenge=challenge,operator='test',hosts={},
                   observed_at=stop-60,free_until=stop+10)
        a,b=socket.socketpair()
        native=Observer(b.detach(),stop)
        self.addCleanup(native.close)
        with a,patch('fresh_h45_sdk_pipe.collect',return_value=reply):
            stream=Stream(a,Window(stop,lambda:True))
            t=threading.Thread(target=respond,args=(stream,None,{pin:cfg},time.time))
            t.start()
            self.assertEqual(native.read(cfg,pin,challenge,lambda:stop-60),reply)
            t.join(1)
            self.assertFalse(t.is_alive())

    def test_reject_extra_operation(self):
        a,b=socket.socketpair()
        with a,b,patch('fresh_h45_sdk_pipe.collect') as api:
            w=Window(int(time.time())+30,lambda:True)
            Stream(b,w).write(encode(dict(configuration='a'*64,challenge='b'*64,action='start')))
            self.assertRaises(ValueError,respond,Stream(a,w),None,{},time.time)
            api.assert_not_called()
