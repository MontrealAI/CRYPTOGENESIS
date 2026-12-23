"""Protocol tests only. No real approval, signing or EC2."""
import socket,threading,time,unittest
from unittest.mock import Mock
from fresh_h45_review_link import Desk,serve,encode,fingerprint
from fresh_h45_provider import digest
from test_fresh_h45_transport import fixture

class Exchange(unittest.TestCase):
    def session(self,tamper=False):
        f=fixture()
        now=int(time.time())
        stop=now+30
        plan=dict(f['plan'],approved_from=now-1,expires=stop+2,
                  stop=dict(f['plan']['stop'],at=stop),cleanup=dict(f['plan']['cleanup'],at=stop+1))
        new=dict(plan,gateway_build='e'*64)
        def record(doc):
            raw=encode(dict(schema='community-00001-private-h45-inactive-controller-decision/1',
                plan=digest(doc),run=plan['run'],transport=digest(f['transport']),action=doc['action'],
                approved_from=now-1,expires=stop+2))
            return raw,fingerprint(raw)
        review=Mock()
        review.scope=dict(run=plan['run'])
        review.initial.return_value=record(plan)
        review.renewed.return_value=record(new)
        a,b=socket.socketpair()
        c,d=socket.socketpair()
        desk=Desk(f['transport'],f['known_hosts'],a.detach(),c.detach(),stop)
        reader=Mock(return_value=('a'*64,'b'*64))
        worker=threading.Thread(target=serve,args=(review,dict(route=dict(template=plan)),None,reader),
                                kwargs=dict(data_fd=b.detach(),pin_fd=d.detach(),run=plan['run'],stop=stop))
        worker.start()
        try:
            self.assertEqual(desk(plan),record(plan))
            desk.evidence({'prior':True},{},{},b'{}')
            if tamper:
                self.assertRaises(ValueError,desk,dict(new,gateway_build='d'*64))
                self.assertRaises(ValueError,desk,new)
            else:self.assertEqual(desk(new),record(new))
        finally:
            desk.close()
            worker.join(3)
        self.assertFalse(worker.is_alive())
        reader.assert_called_once_with(plan['run'],stop)
        review.renewed.assert_called_once_with({'prior':True},'a'*64,{}, {},None,b'{}','b'*64)

    def test_ordered(self):self.session()
    def test_different_build(self):self.session(True)
