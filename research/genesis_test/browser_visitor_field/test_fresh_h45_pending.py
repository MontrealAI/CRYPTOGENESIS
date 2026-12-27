from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fresh_h45_pending import H3, SEATS, canonical, digest, audit, owner_only, inventory, fingerprint


class Reserved(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name).resolve()
        self.root = self.home / 'claims'
        self.root.mkdir(mode=0o700)
        self.request = self.home / 'pending'
        self.run = 'a' * 64
        self.ref = '1' * 64
        raw = canonical(dict(id=self.ref, body={}, proof={}))
        self.request.write_bytes(raw)
        self.request.chmod(0o600)
        self.kw = dict(previous=digest({}), run=self.run, authority='b'*64, rebuilt='c'*64,
                       preview='d'*64, browser_id=self.ref, request_sha=fingerprint(raw))
        for label in ('source','preview','active'):
            for seat in SEATS:
                self.put(f'h4-fresh-{label}-{self.run}-{seat}.claim',
                         dict(run=self.run, decision=self.kw['rebuilt' if label=='active' else 'preview'],
                              wire=digest([label,seat]), seat=seat))
        key = digest(dict(floor=H3, nonce=1))
        for phase, tag, decision, ref in [('run',self.run,'b'*64,'b'*64),
                                          ('sponsor',key,'c'*64,self.ref)]:
            self.put(f'fresh-controller-{phase}-{tag}.claim',
                     dict(role='controller',phase=phase,run=self.run,decision=decision,
                          floor=H3,reference=ref))

    def put(self,name,doc):
        p = self.root / name
        p.write_bytes(canonical(doc)+b'\n')
        p.chmod(0o600)

    def inspect(self):
        with patch('fresh_h45_pending.check_intent') as check:
            result = audit(self.root,self.request,{},**self.kw)
            check.assert_called_once_with({},dict(body={},proof={}),self.ref,1)
            return result

    def test_only_inspects(self):
        before = inventory(self.root)
        self.assertFalse(self.inspect()['activation'])
        self.assertEqual(before, inventory(self.root))

    def test_wrong_request(self):
        self.kw['browser_id'] = '2'*64
        self.assertRaises(ValueError,self.inspect)

    def test_admission_even_in_baseline(self):
        self.put('fresh-controller-admit-4-x.claim',{})
        name = 'fresh-controller-admit-4-x.claim'
        self.kw['previous'] = digest({name:inventory(self.root)[name]})
        self.assertRaises(ValueError,self.inspect)

    def test_missing_seat(self):
        next(self.root.glob('*active*')).unlink()
        self.assertRaises(ValueError,self.inspect)

    def test_owner_no_sponsor(self):
        sponsor = self.home / 'sponsor'
        sponsor.mkdir(mode=0o700)
        self.root = self.home / 'owner'
        self.root.mkdir(mode=0o700)
        for run in ['a'*64,'b'*64]:
            self.put(f'fresh-owner-renew-{run}.claim',
                     dict(role='owner',phase='renew',run=run,floor=H3))
        pins = set(inventory(self.root).values())
        self.assertFalse(owner_only(self.root,sponsor,pins)['settlement'])
        (sponsor/'claimed').touch()
        self.assertRaises(ValueError,owner_only,self.root,sponsor,pins)

    def continuation(self):
        from fresh_h45_resume import Reservation
        with patch('fresh_h45_pending.check_intent'):
            r = Reservation(self.root,self.request,{},digest(inventory(self.root)),**self.kw)
        run='e'*64
        self.put('fresh-controller-run-'+run+'.claim',
                 dict(role='controller',phase='run',run=run,floor=H3,decision='2'*64,reference='2'*64))
        for label in ('source','preview','active'):
            for seat in SEATS:
                self.put(f'h4-fresh-{label}-{run}-{seat}.claim',
                         dict(run=run,decision=('4' if label=='active' else '3')*64,
                              wire=digest([run,label,seat]),seat=seat))
        return r,(run,'2'*64,'3'*64,'4'*64,self.ref,self.request.read_bytes())

    def test_once_preserves_reservation(self):
        r,args=self.continuation()
        before=inventory(self.root)
        self.assertTrue(r.reserve_once(*args))
        after=inventory(self.root)
        self.assertTrue(before.items() <= after.items())
        self.assertEqual(len(after),len(before)+1)
        self.assertRaises(ValueError,r.reserve_once,*args)
        r.used=False
        self.assertRaises(ValueError,r.reserve_once,*args)

    def test_never_replace_request(self):
        r,args=self.continuation()
        self.assertRaises(ValueError,r.reserve_once,*args[:-2],'0'*64,args[-1])
        self.assertRaises(ValueError,r.reserve_once,*args[:-1],args[-1]+b'\n')
        self.request.write_bytes(b'{}')
        self.assertRaises(ValueError,r.reserve_once,*args)

    def test_no_extra_or_missing_claim(self):
        r,args=self.continuation()
        self.put('unexpected.claim',{})
        self.assertRaises(ValueError,r.reserve_once,*args)
        (self.root/'unexpected.claim').unlink()
        next(self.root.glob('fresh-controller-sponsor-*')).unlink()
        self.assertRaises(ValueError,r.reserve_once,*args)

    def test_interrupted_before_owner(self):
        run='9'*64
        self.kw['interrupted']=dict(run=run,preview='7'*64,baseline=digest(inventory(self.root)))
        for label,seats in [('source',SEATS),('preview',SEATS[:1])]:
            for seat in seats:
                self.put(f'h4-fresh-{label}-{run}-{seat}.claim',
                         dict(run=run,seat=seat,decision='7'*64,wire=digest([run,label,seat])))
        self.assertFalse(self.inspect()['settlement'])
        self.kw['interrupted']['preview']='6'*64
        self.assertRaises(ValueError,self.inspect)
        self.kw['interrupted']['preview']='7'*64
        self.put('fresh-controller-run-'+run+'.claim',{})
        self.assertRaises(ValueError,self.inspect)
