"""Independent CPU check. Python standard library only. Execute beside results.json."""
from pathlib import Path
import hashlib, json, math, statistics, struct
from decimal import Decimal as D, getcontext
getcontext().prec=60
def check(ok):
    if not ok: raise ValueError('verification failed')
def read(name):
    return json.loads((Path(__file__).parent/name).read_text())
def f(x): return struct.unpack('<f',struct.pack('<f',x))[0]
def root(x):
    y=max(x,math.sqrt(x))
    for _ in range(9):
        t=math.tanh(y)
        y+=(x-y*t)/(t+y*(1-t*t))
    check(abs(y*math.tanh(y)/x-1)<3e-15)
    return y
def precise(x):
    x=D(x)
    y=max(x,x.sqrt())
    for _ in range(10):
        e=(2*y).exp()
        t=(e-1)/(e+1)
        y+=(x-y*t)/(t+y*(1-t*t))
    return y

data=read('results.json')
p=data['coeffs']
check(len(p)==256 and all(f(v)==v for v in p))
def cubic(x):
    if x>=9:return x
    t=f(x*f(64/9))
    i=min(63,int(t))
    a,b,c,d=p[i*4:i*4+4]
    u=f(t-i)
    return f(f(math.sqrt(x))*f(a+f(u*f(b+f(u*f(c+f(u*d)))))))
def eq7(x):
    s=f(math.sqrt(x))
    a=f(s+f(x*f(s+f(.07753391))))
    den=f(f(f(f(x*x)**2)*x)+f(f(a+f(1.7774181))**2))
    return f(x+f(f(f(3.187601)*s)/den))
coef=list(map(f,[.00011,.00039,.00171,.00654,.02174,.06320,.16084,.35550,.66667,1]))
def hunt(x):
    q=coef[0]
    for c in coef[1:]:q=f(f(x*q)+c)
    return f(math.sqrt(f(f(x*x)+f(x/q))))

seen={f(9*(i+.5)/8192) for i in range(8192)} | {9*i/64 for i in range(1,65)}
overlaps=[]
summary={name:[0,0,0] for name in ['equation7','hunt9','cubic']}
for key,n,xof in [('log',32768,lambda i:10**(8*i/32767-6)),
                  ('linear',16384,lambda i:12*(i+.125)/16384),
                  ('shallow',4096,lambda i:10**(6*i/4096-12))]:
    rows=[]
    for i in range(n):
        x=f(xof(i))
        while x in seen:
            overlaps.append(x)
            x=struct.unpack('<f',struct.pack('<I',struct.unpack('<I',struct.pack('<f',x))[0]+1))[0]
        seen.add(x)
        rows.append((x,root(x)))
    for name,fn in [('equation7',eq7),('hunt9',hunt),('cubic',cubic)]:
        scores=data['scores'][name][key]
        errors=[abs(fn(x)/r-1) for x,r in rows]
        check(abs(max(errors)-scores['max'])<1e-14)
        counts=[sum(e<=g for e in errors) for g in [1e-2,1e-4,1e-6]]
        check(counts==scores['passed'])
        summary[name]=[a+b for a,b in zip(summary[name],counts)]
check(overlaps==data['overlaps'])
for method in data['scores'].values():
    for row in method.values():
        x,r,y=row['worst']
        check(abs(precise(x)/D(r)-1)<D('1e-14') and abs(abs(y/r-1)-row['max'])<1e-14)
timings={}
for file in ['timing.json','thread.json']:
    record=read(file)
    medians=record['median_ns_per_point']
    rows=record['rounds']
    check(len(rows)==11)
    for k,m in medians.items():
        check(statistics.median(r['draws'][k] for r in rows)==m*32768)
    dt=medians['eq7N2']-medians['cubic']
    gaps=[(r['draws']['eq7N2']-r['draws']['cubic'])/32768 for r in rows]
    report=dict(zero_durations=sum(t==0 for r in rows for t in list(r['draws'].values())+[r['restore_ns'],r['build_ns']]),
        wins=sum(gap>0 for gap in gaps),min_gap_ns=min(gaps),max_gap_ns=max(gaps))
    if report['zero_durations']==0 and dt>0:
        report['build_break_even_calls_at_medians']=math.ceil(record['median_build_ns']/dt)
        report['restore_break_even_calls_at_medians']=math.ceil(record['median_restore_ns']/dt)
    timings[file]=report
for item in read('sources.json')['entries']:
    key='arxiv:'+item['entry']['ref'].split('v')[0]
    check(hashlib.sha256(key.encode()).hexdigest()==item['canonical_sha256'])
bounds=data['arithmeticOnly']
check(bounds['stepRatios']==[.63,.76,.51,.79])
check(abs(bounds['breakEvenShare']-2/41)<1e-14)
for r in bounds['transfer']:
    check(abs(r['speedFactor']-1/(1.01-.205*r['share']))<1e-14)
print(json.dumps(dict(accepted=summary,precise_worst_checks=30,timing_audit=timings),indent=2))
