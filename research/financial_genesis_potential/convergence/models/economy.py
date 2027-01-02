"""Synthetic price/acceptance stresses on actual batch sizes. Units are points, not SOV or dollars."""
from itertools import product
from pathlib import Path
import io,zipfile,json,csv
assert __debug__
def save(n,h,r):
 with open(n+'.csv','w') as f:
  w=csv.writer(f);w.writerow(h.split());w.writerows(r)
jobs=[range(k) for k in [7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7]]
assert len(jobs)==28 and sum(map(len,jobs))==196
# Immediate cost before receipts. Every expense due regardless of revenue.
rows=[]
for fee,delay,failure,storage in product(range(5),[0,1,4,28],[0,4,14,28],[0,1,3]):
 costs=[len(j)+storage for j in jobs];receipts=[0]*(28+delay)
 for i,j in enumerate(jobs):
  if i>=failure:receipts[i+delay]=fee*len(j)
 steps=[]
 for i,x in enumerate(receipts):steps.extend([-(costs[i] if i<28 else 0),x])
 bal=0;minimum=0
 for x in steps:bal+=x;minimum=min(minimum,bal)
 needed=-minimum
 def solvent(b):
  for x in steps:
   b+=x
   if b<0:return False
  return True
 assert solvent(needed) and (not needed or not solvent(needed-1))
 rows.append([fee,delay,failure,storage,needed,bal,int(bal>=0),sum(costs)])
save('runway','price delay lost_start_batches overhead minimum_opening net nonnegative fully_prefunded',rows)
# Six opportunities using archived claim counts. Admitted choices are mutually exclusive per lot.
# x consumes existing budget, y native ticks, v surplus before a separate charge on ticks.
def solve(cash,credit,cap,rate,substitute):
 menus=[]
 for i,j in enumerate(jobs[:6]):
  w=len(j);v=w*3+i;fees=w//2+1
  # no purchase, cash, credit against independent limit, mixed native, equal portable substitute
  options=[(0,0,0,0),(fees,0,0,v),(0,fees,0,v-2)]
  if i%2==0:
   options.append((1,0,fees-1,v))
   if substitute:options.append((1,0,0,v-rate*(fees-1)))
  menus.append(options)
 dp={(0,0,0):0}
 for menu in menus:
  nxt={}
  for (a,b,c),score in dp.items():
   for x,y,z,v in menu:
    key=a+x,b+y,c+z
    if all(u<=lim for u,lim in zip(key,(cash,credit,cap))):nxt[key]=max(nxt.get(key,-1),score+v)
  dp=nxt
 return max((v-rate*k,-k) for (i,j,k),v in dp.items())
# Independent full enumeration, same input economics with explicit alternative labels
def brute(cash,credit,cap,rate,sub):
 best=(0,0)
 for order in product(*[('SCBNT' if sub else 'SCBN') if i%2==0 else 'SCB' for i in range(6)]):
  a=b=k=v=0
  for i,op in enumerate(order):
   if op=='S':continue
   n=len(jobs[i]);f=n//2+1;v+=3*n+i
   if op=='C':a+=f
   if op=='B':b+=f;v-=2
   if op in 'NT':a+=1;v-=rate*(f-1)
   if op=='N':k+=f-1
  if a<=cash and b<=credit and k<=cap:best=max(best,(v,-k))
 return best
rows=[]
for cash,credit,cap,rate,sub in product([0,2,5,9,20],[0,4,12,30],[3,8,16],[0,1,4,10],[0,1]):
 ref=solve(cash,credit,0,rate,sub);s=solve(cash,credit,cap,rate,sub)
 assert s==brute(cash,credit,cap,rate,sub) and ref==brute(cash,credit,0,rate,sub)
 assert s>=ref and (not sub or s==ref)
 rows.append([cash,credit,cap,rate,sub,ref[0],s[0],-s[1],s[0]-ref[0]])
save('choice','cash credit cap charge equivalent no_issue best ticks gain',rows)
# Sovereign monetary accounting model. Ranges include one atom beyond each bound.
U=10**9;F=52200000*U;caps=[500000000*U,200000000*U,150000000*U,97800000*U]
assert F+sum(caps)==10**18
def action(s,op,v,authorized):
 # issued lifetime, reserved for work, earned unpaid, cap, prospect limit
 i,r,e,c,l=s
 if not authorized or type(v)!=int or v<=0:return s
 if op=='book' and v<=min(l,c-i-r-e):r+=v;l-=v
 elif op=='earn' and v<=r:r-=v;e+=v
 elif op=='pay' and v<=e:e-=v;i+=v
 elif op=='release' and v<=r:r-=v
 elif op=='freeze':l=0
 return i,r,e,c,l
out=[]
for cap in caps:
 for v in [0,1,cap-1,cap,cap+1]:
  s=(0,0,0,cap,cap);b=action(s,'book',v,True)
  assert b[1]==(v if 0<v<=cap else 0)
  e=action(action(b,'freeze',1,True),'earn',v,True);p=action(e,'pay',v,True)
  assert p[0]==b[1] and action(p,'pay',v,True)==p
  out.append([cap,v,b[1],e[2],p[0]])
save('caps','limit request reserved earned issued',out)
seen={(0,0,0,6,6)};stack=list(seen);edges=0
while stack:
 s=stack.pop()
 for op,v,a in product(['book','earn','pay','release','freeze','burn'],range(-1,9),range(2)):
  x=action(s,op,v,a);edges+=1
  assert sum(x[:3])<=6 and min(x)>=0 and x[0]>=s[0] and x[-1]<=s[-1]
  assert a or s==x
  if x[2]<s[2]:assert op=='pay' and s[2]-x[2]==x[0]-s[0]
  if x not in seen:seen.add(x);stack.append(x)
save('states','issued booked earned cap allowance',sorted(seen))
print(len(seen),edges)
