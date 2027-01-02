"""Bounded rights ledger. No implicit transfers or new authority after loss."""
import itertools,csv,json,sqlite3,subprocess,sys,os
assert __debug__
# A retained client record is a lower bound only. A later decision can be hidden.
with open('portable.csv','w') as f:
 w=csv.writer(f);w.writerow('visible paid_through client_floor result'.split())
 for h in range(18,47):
  for actual in range(h,47):
   for floor in range(18,actual+1):
    out='PROVEN_STALE' if floor>h else 'UNKNOWN'
    assert out!='PROVEN_STALE' or actual>h
    w.writerow([h,actual,floor,out])
# For an online operation, require a live matching pre-existing grant, exclusive fencing,
# outcome reconciliation and protected funding, even if exact stale replay is possible.
def select(flag):
 mandate,epoch,service,offer,cover,proof,dispute,earned,receipt=flag
 if receipt:return 'NO_RETRY'
 if earned:return 'KEEP_DUE'
 if not all([mandate,epoch,service,offer,cover]):return 'NO_NEW_ORDER'
 if dispute or not proof:return 'REVIEW'
 return 'ACCEPT'
with open('admission.csv','w') as f:
 w=csv.writer(f);w.writerow('mandate epoch independent_service offer secured proof dispute earned paid decision'.split())
 for bits in itertools.product(range(2),repeat=9):
  v=select(bits)
  assert (v=='ACCEPT')==(bits==(1,1,1,1,1,1,0,0,0))
  if bits[-2:] == (1,0):assert v=='KEEP_DUE'
  w.writerow([*bits,v])
# Actual synthetic autonomous procurement. Immutable earned ledger and exact settlement id.
# Identical service, optional synthetic money, earned budget reserved before award.
def sim(price,opening,paid_at,quality,stop,route):
 scale=10**9 if route=="native" else 1
 opening*=scale;price*=scale
 cash=opening;receivable={};earned={};done=set();orders=[];rev=0;spent=0;retired=False
 for t in range(12):
  r=receivable.pop(t,0);rev+=r;cash+=r
  if t>=stop:retired=True
  if not retired and t<8:
   # required quality >= 3, price from eligible competitive offers, no cash from Founder
   bids=[(3,3),(2,2),(4,5)]
   cost=scale*min(p for p,q in bids if q>=3)
   if price>=cost and cash>=cost:
    cash-=cost;orders.append(t)
    if quality or t%2==0:
     earned[t]=cost;receivable[t+paid_at]=price
    else:cash+=cost
  for k in list(earned):
   if t>=k+2:assert k not in done;done.add(k);spent+=earned.pop(k)
  assert opening+rev==cash+sum(earned.values())+spent and cash>=0
 assert not earned and not receivable
 return len(orders),len(done),rev//scale,spent//scale,cash//scale
with open('productive.csv','w') as f:
 w=csv.writer(f);w.writerow('price opening delay quality retire rail orders accepted revenue paid ending'.split())
 for args in itertools.product(range(2,7),range(0,13,3),range(1,5),range(2),[0,3,8]):
  both=[sim(*args,mode) for mode in ['existing','native']]
  assert both[0]==both[1]
  for mode,result in zip(['existing','native'],both):w.writerow([*args,mode,*result])
