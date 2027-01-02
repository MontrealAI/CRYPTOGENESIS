from descending_offer import *
from dataclasses import replace
from prospective_policy import atom_floor
b=Bid('qualified',3000,100,110,40,True,True)
free=Bid('ordinary',0,50,55,10,True,True)
decline=Bid('decline',0,0,0,0,True,True)
book=[b,free,decline]
args=dict(r0=6000,p=5,h=1,progress_verified=True,optional=True,secured_cash=50,room=3000,review=True,complete=True)
def check(what,**kwargs):
 reason,chosen,cap=invitation(book,**dict(args,**kwargs))
 assert reason==what,(reason,what)
 return chosen,cap
assert check('await-or-decline')==(None,187)
assert check('ordinary-reapproved',override=True)==(b,187)
assert check('voluntary-invitation',h=8)[0]==b
assert check('ordinary-nonoptional',optional=False)[0]==b
assert check('no-verified-progress',progress_verified=False)[0] is None
assert check('ordinary-reapproved',progress_verified=False,override=True)[0]==b
assert check('hold',review=False,override=True)[0] is None
assert check('hold',complete=False,override=True)[0] is None
assert check('ordinary-zero-issue',secured_cash=39,override=True)[0]==free
assert check('ordinary-zero-issue',room=2999,override=True)[0]==free
assert check('ordinary-zero-issue',secured_cash=0,override=True)[0]==decline
book=[replace(b,opt_in=False),free,decline]
assert check('await-or-decline',h=8)[0] is None
assert check('ordinary-reapproved',h=8,override=True)[0]==book[0]
book=[replace(b,consent=False),free,decline]
assert check('ordinary-zero-issue',override=True)[0]==free
book=[b,free,decline,Bid('inferior',100,65,69,0,True,True)]
assert check('await-or-decline')[0] is None
assert check('ordinary-reapproved',override=True)[0]==b
book=[b,free,decline,replace(free,id='equivalent',upper=101,lower=100)]
assert check('ordinary-zero-issue',override=True)[0].atoms==0
print('17 schedule controls PASS; no automatic funding, bypass, or inferior substitution')
