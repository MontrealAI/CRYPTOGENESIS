"""Synthetic calibration and economic bounds. Deterministic, no report earns a live payment."""
from fractions import Fraction as F
from itertools import combinations,product
from math import comb
import json

def records(i):
    # synthetic commissioned inventory: correct work retrieves all three fields
    a,b,c=(i*53+2)%101,(i*17+35)%103,(i*29+7)%107
    return (a,b,c)
def calibrated():
    tallies={}
    for style in ('enrolled','sample','full','appeal'):
        fail=wrong=appeals=unresolved=cost=0
        for i in range(1,601):
            faithful=records(i)
            for valid in (True,False):
                answer=list(faithful)
                if not valid:answer[i%3]+=1
                unavailable=i%12==0
                if style=='enrolled':out=True
                elif style=='sample':out=bool(not unavailable and answer[0]==faithful[0]);cost+=1
                else:
                    cost+=3
                    out=None if unavailable else tuple(answer)==faithful
                    if out is None and style=='appeal':
                        appeals+=1;cost+=5
                        if i%60!=0:out=tuple(answer)==faithful
                if out is None:unresolved+=1
                if valid and out is not True:fail+=1
                if not valid and out:wrong+=1
        tallies[style]=dict(valid_not_paid=fail,false_accept=wrong,unresolved=unresolved,
                 appeals=appeals,resource_cost=cost,each_class=600)
    return tallies
def price(h,s,c,r,b,x,limit):
    # h,s success counts per 600, cost c, reservation r, bounded outside benefit b
    # coalition premium x once when >=2. One real unit strict margin per coalition.
    if not 0<=s<h<=600:return None
    def ceil(a,b):return (a+b-1)//b
    floors=[ceil(600*(c+r+1),h)]
    for n in range(1,5):
        floors.append(ceil(600*(n*(c+b)+(x if n>=2 else 0)+1),n*(h-s)))
    p=max(floors)
    if 4*p+4*8>limit:return None
    return p

def gain(p,h,s,c,r,b,x):
    # all subsets, each member may defect, stay outside, or perform.
    # Outside utility r. Premium requires at least two actually defective providers.
    honest=h*p-600*c
    deltas=(0,s*p+600*b-honest,600*r-honest)
    return max(sum(deltas[i] for i in z)+(600*x if z.count(1)>=2 else 0)
               for z in product(range(3),repeat=4) if any(z))
def compare():
    cases=passed=0
    for h,s in ((590,0),(590,60),(550,120),(500,300),(300,300),(0,0)):
        for c,r,b,x,cap in product((1,3,7),(0,2),(0,2,6),(0,3,9),(40,72,160)):
            p=price(h,s,c,r,b,x,cap)
            q=next((a for a in range((cap-32)//4+1) if gain(a,h,s,c,r,b,x)<=-600),None)
            assert p==q,(p,q,h,s,c,r,b,x,cap)
            cases+=1;passed+=int(p is not None)
    return cases,passed

def control():
    # Service reliability only. Independent owner domains, no fabricated real risk estimates.
    # Count bad service at a threshold, including external opportunity to withhold up to a seats.
    # Exact adversarial seats subtracted first, then random unavailability among the rest.
    def tail(n,q,a,p):
        k=n-q-a
        if k<0:return F(1)
        N=n-a
        d=p.denominator;m=p.numerator
        mass=(d-m)**N;good=mass
        for j in range(1,k+1):
            mass=mass*(N-j+1)*m//(j*(d-m))
            good+=mass
        return 1-F(good,d**N)
    assert tail(5,4,0,F(1,10))==F(4073,50000)
    rows=[]
    for p in (F(1,100),F(1,10)):
        for epoch in (1,10,100):
            for withheld in (0,1,3):
                # 1000 service intervals. Joint bound on failure on an epoch, including persistent exit before refresh.
                # p per epoch start plus a 1/1000 independent per-interval permanent exit hazard.
                pe=1-(1-p)*F(999,1000)**epoch
                draws=1000//epoch
                for n in (4,13,20,32,49,64,88,128,192,256):
                    q=2*n//3+1
                    if 2*q-n<=withheld:continue
                    single=tail(n,q,withheld,pe)
                    # Jointly charge all validator intervals, enrolment, staffed spare capacity for every forced exit.
                    seats=n+withheld
                    cost=1000*(seats+3+3)+draws*(n+2*withheld)
                    rows.append([str(p),epoch,withheld,n,q,seats,cost,float(single),float(min(1,single*draws)),single*draws<=F(1,1000)])
    frontier={}
    for p,w in product(('1/100','1/10'),(0,1,3)):
        v=[r for r in rows if r[0]==p and r[2]==w and r[-1]]
        frontier[p+'-'+str(w)]=min(v,key=lambda r:(r[6],r[8])) if v else None
    return dict(columns='p epoch withheld seats quorum staffed cost conditional_shortfall horizon_union feasible'.split(),rows=rows,winners=frontier,
        shared_20=float(tail(5,4,0,F(1,10))),separate_20=float(tail(20,14,0,F(1,10))))
if __name__=='__main__':
    h,s,c,r,b,x=590,60,3,2,2,3
    p=price(h,s,c,r,b,x,160)
    assert gain(p-1,h,s,c,r,b,x)>-600
    print(json.dumps(dict(calibration=calibrated(),grid=compare(),representative=dict(price=p,maximum_gain=str(F(gain(p,h,s,c,r,b,x),600)),one_lower=str(F(gain(p-1,h,s,c,r,b,x),600)),envelope=4*p+32),
        committees=control()),indent=1))
