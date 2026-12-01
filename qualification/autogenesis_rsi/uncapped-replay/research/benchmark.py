"""Closed mathematical verification only. No generated code is evaluated."""
from fractions import Fraction
import random, itertools, hashlib, json
DOM=('shares','routes')
CAP=16
def corpus(domain, seed, held=False):
    r=random.Random(seed)
    variants=range(10)
    sizes=(16,31,64,127,255) if not held else (15,32,63,128,257,509)
    return [(r.getrandbits(64),domain,v,r.choice(sizes),r.randrange(1,13)) for v in variants for i in range(48 if held else 20)]
def shares(x,quota,variant):
    # Hamilton apportionment with deterministic lowest-index tie rule.
    w=list(x)
    if variant==7:w=[min(t,16) for t in w]
    if variant==8:w=[t+1 for t in w]
    den=sum(w)
    if den==0:return (quota,0,0,0) if variant==9 else (0,0,0,0)
    factor=quota+(variant==6)
    num=[t*factor for t in w]; base=[t//den for t in num]
    if variant==1:return tuple(base)
    if variant==2:return tuple(round(Fraction(t,den)) for t in num)
    if variant==3:order=sorted(range(4),key=lambda i:(-(num[i]%den),-i))
    elif variant==4:order=sorted(range(4),key=lambda i:(-w[i],i))
    elif variant==5:order=sorted(range(4),key=lambda i:(num[i]%den,i))
    else:order=sorted(range(4),key=lambda i:(-(num[i]%den),i))
    for i in order[:factor-sum(base)]:base[i]+=1
    return tuple(base)
def route(x,q,variant):
    a,b,c,d=x
    # Inputs are delays. Path IDs are part of the accepted outcome.
    costs=[a+b,c+d,a+q+d,c+q+b,a+b+c+d,2*q]
    if variant==1:costs[5]+=1
    if variant==2:costs[0]=max(a,b)
    if variant==3:costs[2]-=q
    if variant==4:costs[4]=min(a+b,c+d)
    if variant==5:costs[1]=c+c
    if variant==6:costs=[min(t,16) for t in costs]
    if variant==7:costs[3]=sum((c,q,d))
    if variant==8:costs[5]=q
    key=(lambda i:(costs[i],-i)) if variant==9 else (lambda i:(costs[i],i))
    i=min(range(6),key=key);return (i,costs[i])
def oracle(domain,x,q):
    if domain=='shares':
        if not sum(x):return (0,0,0,0)
        t=[Fraction(w*q,sum(x)) for w in x]
        floors=[a.numerator//a.denominator for a in t]
        # Successively award largest positive residual using exact rationals.
        residual=[a-b for a,b in zip(t,floors)]
        for _ in range(q-sum(floors)):
            i=max(range(4),key=residual.__getitem__);floors[i]+=1;residual[i]=-1
        return tuple(floors)
    paths=((0,1),(2,3),(0,4,3),(2,4,1),(0,1,2,3),(4,4))
    cost=x+(q,); return min(((i,sum(cost[k] for k in p)) for i,p in enumerate(paths)),key=lambda v:(v[1],v[0]))
def actual(domain,x,q,v):return (shares if domain=='shares' else route)(x,q,v)
# Terms: (x,y,scale,constant,modulus). When modulus is 0, clamp only.
def parse(data):
    o=json.loads(data)
    if type(o) is not dict or set(o)!={'generators'} or type(o['generators']) is not list or not (1<=len(o['generators'])<=8):raise ValueError('object schema')
    out=[]
    for t in o['generators']:
        if type(t) is not list or len(t)!=4:raise ValueError('need four terms')
        s=[]
        for e in t:
            if type(e) is not list or len(e)!=5 or any(type(v) is not int for v in e) or any(abs(v)>12 for v in e[:4]) or e[4] not in (0,2,3,4,5,7,11,13,17,31):raise ValueError('term outside grammar')
            s.append(tuple(e))
        out.append(tuple(s))
    return list(dict.fromkeys(out))
def base():
    c=lambda a,b,s,d,m=0:(a,b,s,d,m)
    x,y,n,z,k=c(1,0,0,0),c(0,1,0,0),c(0,0,1,0),c(0,0,0,0),c(0,0,0,1)
    templates=[(x,y,n,z),(n,x,y,k),(z,z,z,z),(n,n,n,n),(x,x,x,x),(x,y,x,y),(x,y,y,x),(n,z,n,z),(z,n,z,n),(k,k,n,z),(x,z,x,z),(n,n,k,k),(x,y,c(1,1,0,0),z),(x,y,c(-1,0,1,0),c(0,-1,1,0)),(k,k,k,k),(x,y,c(0,0,1,-1),c(0,0,1,1))]
    r=random.Random(9123)
    terms=[x,y,n,z,k,c(1,-1,0,0,7),c(1,0,0,0,3),c(0,1,0,0,5),c(-1,0,1,0),c(1,1,0,0),c(1,-1,0,0),c(0,0,1,-1),c(0,0,0,2)]
    return list(dict.fromkeys(templates+[tuple(r.choices(terms,k=4)) for _ in range(128)]))
def test_input(uid,scale,recipe,repeat):
    r=random.Random((uid<<8)^repeat);x=r.randrange(scale+1);y=r.randrange(scale+1)
    def v(t):
        a,b,c,d,m=t
        w=a*x+b*y+c*scale+d
        return max(0,min(scale,w if m==0 else w%m))
    return tuple(map(v,recipe))
class Search:
    def __init__(self,cases):
        self.cases=cases; self.cache={};self.refs={}
    def coverage(self,recipe,rep):
        key=(recipe,rep)
        if key not in self.cache:
            bits=0
            for i,(uid,dom,mut,s,q) in enumerate(self.cases):
                vals=test_input(uid,s,recipe,rep)
                refkey=(dom,vals,q)
                if refkey not in self.refs:self.refs[refkey]=oracle(dom,vals,q)
                ref=self.refs[refkey]
                truth=actual(dom,vals,q,0)
                if truth!=ref:raise AssertionError((dom,vals,q,ref,truth))
                if actual(dom,vals,q,mut)!=ref:bits|=1<<i
            self.cache[key]=bits
        return self.cache[key]
    def fit(self,candidates):
        pool=list(dict.fromkeys(candidates));chosen=[];used=set();left=(1<<len(self.cases))-1
        for _ in range(CAP):
            opts=[(t,j) for t in pool for j in range(2) if (t,j) not in used]
            t,j=max(opts,key=lambda p:(self.coverage(*p)&left).bit_count())
            chosen.append((t,j));used.add((t,j));left &= ~self.coverage(t,j)
        return chosen
    def result(self,policy,witness=False):
        remaining=(1<<len(self.cases))-1;probes=0;w=[]
        cases=[0,0]
        for t,j in policy:
            if witness:
                for i,(uid,dom,mut,s,q) in enumerate(self.cases):
                    if remaining>>i&1 and self.coverage(t,j)>>i&1:
                        x=test_input(uid,s,t,j)
                        w.append([uid,dom,mut,s,q,x,oracle(dom,x,q),actual(dom,x,q,mut)])
            probes+=remaining.bit_count();remaining &= ~self.coverage(t,j)
        nd=sum(c[2]!=0 for c in self.cases)
        ok=sum(1 for i,c in enumerate(self.cases) if c[2]==0 and not (remaining>>i&1))
        return dict(found=len(self.cases)-remaining.bit_count(),defective=nd,false_claims=ok,compliant=len(self.cases)-nd,probes=probes,**({'witnesses':w} if witness else {}))
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
