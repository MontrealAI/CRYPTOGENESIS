"""Desktop trial on the already protected owner route. No public ingress."""
from unittest import TestCase
from hashlib import sha256
from fresh_h45_https import units
from fresh_h45_timer_handoff import Timers,digest
import test_fresh_h45_timer_handoff as fixture
import fresh_h45_active_delivery as live
import fresh_h45_preview_delivery as preview


class Desktop(TestCase):
    def test_owner_only(self):
        data=units('a'*64,'10.0.0.1','8.8.8.8',None,100,200,210,b'edge',sha256(b'edge').hexdigest())
        for suffix in ('.socket','.service'):
            body=data['omega-h45-'+'a'*64+suffix]
            self.assertIn(b'IPAddressDeny=any\nIPAddressAllow=8.8.8.8/32\n',body)
        f=fixture.Handoff()
        f.setUp()
        f.c.s['addresses']=f.c.s['addresses'][:1]
        f.c.s['controls']['cleanup'].pop()
        f.c.s['controls_pin']=digest(f.c.s['controls'])
        f.jobs.pop('rule3')
        t=Timers(f.c,f.s,lambda:900)
        self.assertRaises(ValueError,t.live)
        f.c.inspect.return_value[1].pop()
        self.assertTrue(t.handoff(f.backup,digest(f.backup))['stop']['armed'])
        self.assertEqual(len(f.jobs),4)
        t.stop_and_reconcile('run')
        self.assertFalse(f.jobs)

    def test_exact_stock_path(self):
        for command in (live.REMOTE,preview.REMOTE):
            compile(command,'<guest>','exec')
            self.assertIn(repr(preview.STOCK_ENTRY),command)
        compile(preview.STOCK_ENTRY,'<stock>','exec')
        ns={}
        exec(preview.STOCK_ENTRY.split('sys.path=UniqueStock')[0],ns)
        base='/opt/sovereign/pending-kit/candidate/baseline'
        source='/opt/sovereign/h45-inactive/sources'
        p=ns['UniqueStock']([base,source,'other'])
        p[:0]=[base,source]
        self.assertEqual(p.count(base),1)
        self.assertIn('other',p)
        p[:0]=[base,'different']
        self.assertEqual(p.count(base),2)
