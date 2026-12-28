import unittest
from dataclasses import replace
from procedure import State, Proposal, Review, Context, identity, digest, authorize, certify


def initial(p, signals):
    return signals[0] == p.specification


def second(p, signals):
    return signals[1] == digest([p.migration,p.interpretation,p.evidence_policy])


def third(p, signals):
    return signals[2] == digest([p.reconstruction,p.successor,p.revision,p.origin])


def refuse(p, signals):
    return False


class Evolution(unittest.TestCase):
    def setUp(self):
        self.code={identity(f):f for f in (initial,second,third,refuse)}
        self.money=dict(balances={'A':10**18-10,'B':3},escrow=5,transit=2,issuance=0,
                        owners={'escrow':'A','transit':'B'},beneficiary='B',
                        claims=['active','pending'],debts={'A':1},receipts=['B paid 3'])
        self.s=State('fixture',identity(initial),digest(self.money))
        self.p=Proposal('first','fixture',self.s.procedure,1,identity(second),1,2000000,2,
                        'spec','meaning','migration','recipe','policy')
        rosters=tuple(frozenset(k+str(i) for i in range(4)) for k in 'grv')
        self.c=Context(1,rosters,frozenset.union(*rosters),frozenset(['founder','owner']),
                       rosters[2],1296000,1296001)
        self.a=Review(digest(vars(self.p)),1,rosters,self.c.required,('spec','',''))
        self.s=replace(self.s,height=1,tip='unrelated')

    def apply(self,s,p,a,c):
        args=s,p,a,c,self.code,self.money,self.money
        return certify(*args,authorize(*args),c.validators)

    def test_chain(self):
        def replay():
            s=self.apply(self.s,self.p,self.a,self.c)
            p=replace(self.p,name='two',predecessor=s.procedure,revision=2,at_height=3,
                      successor=identity(third),published=1296002,expiry=5000000)
            a=replace(self.a,terms=digest(vars(p)),signals=('',digest(['migration','meaning','policy']),''))
            c=replace(self.c,ratified=2592000,now=2592010)
            s=self.apply(s,p,a,c)
            p=replace(p,name='three',predecessor=s.procedure,revision=3,at_height=4,
                      successor=identity(refuse),published=2592011)
            c=replace(c,ratified=3888000,now=3888010)
            a=replace(a,terms=digest(vars(p)),signals=('','',digest(['recipe',p.successor,3,p.origin])))
            return self.apply(s,p,a,c)
        end=replay()
        self.assertEqual(end,replay())
        self.assertEqual(end.used,('first','two','three'))
        self.assertEqual(end.economy,self.s.economy)
        with self.assertRaises(ValueError):
            self.apply(end,self.p,self.a,self.c)

    def test_refusals(self):
        for change in [dict(generation=2),dict(ratified=1295999),dict(now=self.p.expiry),
                       dict(eligible=frozenset()),dict(required=frozenset(['founder','custodian']))]+[
                       dict(blockers=frozenset([b])) for b in ('hold','veto','conflict','revoked')]:
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.apply(self.s,self.p,self.a,replace(self.c,**change))
        for field in self.money:
            with self.subTest(field=field),self.assertRaises(ValueError):
                authorize(self.s,self.p,self.a,self.c,self.code,self.money,{**self.money,field:None})
        for p in [replace(self.p,origin='LIGHT'),replace(self.p,specification='altered'),
                  replace(self.p,predecessor=self.p.successor)]:
            with self.assertRaises(ValueError):
                self.apply(self.s,p,self.a,self.c)
        with self.assertRaises(ValueError):
            self.apply(self.s,self.p,replace(self.a,signals=('',digest(['migration','meaning','policy']),'')),self.c)

    def test_certification(self):
        args=self.s,self.p,self.a,self.c,self.code,self.money,self.money
        staged=authorize(*args)
        self.assertEqual(self.s.revision,0)
        for cert,votes in [(staged,frozenset()),('wrong',self.c.validators)]:
            with self.assertRaises(ValueError):
                certify(*args,cert,votes)
        done=certify(*args,staged,self.c.validators)
        with self.assertRaises(ValueError):
            certify(done,*args[1:],staged,self.c.validators)
