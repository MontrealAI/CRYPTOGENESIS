"""In-process relay packets only. No signatures, host access or submission."""
import unittest
from unittest.mock import Mock
from fresh_h45_relay import ORDER,serve,encode,fingerprint,parse
from fresh_h45_exchange import context


class Relay(unittest.TestCase):
    def setUp(self):
        self.run,self.prior,self.final="1"*64,"2"*64,"3"*64
        self.control,self.peer=Mock(),Mock()
        self.control.window.left.return_value=5
        self.frames=[encode(dict(context=context(self.run,self.prior if i==0 else self.final,
                    200,i,str(i)*64),ref="e"*64,payload={})) for i in range(4)]
        self.control.read.side_effect=self.frames
        def response():
            data=self.peer.write.call_args.args[0]
            return encode(dict(context=parse(data)["context"],request=fingerprint(data),result={}))
        self.peer.read.side_effect=response

    def test_cutover(self):
        import threading
        done=threading.Event()
        def write(raw):
            if parse(raw)["context"]["index"]==3:done.set()
        self.control.write.side_effect=write
        def cut():
            self.assertEqual(self.peer.write.call_count,1)
            return self.final,"4"*64
        def edge(pin):
            self.assertEqual(pin,"4"*64)
            self.assertTrue(done.wait(2))
        serve(self.control,self.peer,self.run,self.prior,200,cut,edge,Mock())
        self.assertEqual(self.peer.write.call_count,4)

    def test_stale_build(self):
        start=Mock()
        with self.assertRaises(ValueError):
            serve(self.control,self.peer,self.run,self.prior,200,
                  lambda:(self.prior,"4"*64),start,Mock())
        start.assert_not_called()
        self.peer.close.assert_called_once()
