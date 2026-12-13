"""Measure only read-only status file collection. All state changes stay serial."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from time import monotonic_ns, process_time_ns
from math import ceil

from contract import NS, check, encode, loads

PHASES=('intake','pending','seal','verify','outbox','snapshot','append')


class Observer:
    def __init__(self, read, names, pids, width, trace):
        check(type(width) is int and 1<=width<=len(names),'invalid status width')
        check(len(set(names))==len(names)==len(set(pids))==len(pids) and
              all(type(p) is int and p>0 for p in pids),'duplicate or missing role or PID')
        self.read,self.names,self.pids,self.width=read,tuple(names),dict(zip(names,pids)),width
        self.pool=ThreadPoolExecutor(max_workers=width) if width>1 else None
        self.trace=trace
        self.row=None

    def close(self):
        if self.pool:
            self.pool.shutdown(wait=True,cancel_futures=True)

    @contextmanager
    def event(self,h,kind,zero):
        self.row=dict(height=h,label=kind,width=self.width,polls=0,reads=0,retries=0,errors=0,phases={},pending_reads=[0,0])
        try:
            yield self.row
            self.row['complete']=True
        except BaseException:
            self.row.update(complete=False,errors=self.row['errors']+1)
            raise
        finally:
            if self.trace:
                self.trace.write(encode(self.row)+b'\n')
                self.trace.flush()
            self.row=None

    @contextmanager
    def measure(self,name):
        row=self.row
        start,cpu=monotonic_ns(),process_time_ns()
        try:
            yield
        finally:
            if row is not None:
                row['phases'][name]=[monotonic_ns()-start,process_time_ns()-cpu]

    def gather(self,roles,deadline=None):
        ordered=[r for r in self.names if r in roles]
        check(len(ordered)==len(roles),'unknown or duplicate role')
        if self.row is not None:
            self.row['reads']+=len(ordered)
        if self.pool:
            remaining=None if deadline is None else max(0,(deadline-monotonic_ns())/NS)
            values=self.pool.map(self.read,ordered,timeout=remaining)
        else:
            values=map(self.read,ordered)
        states=dict(zip(ordered,values,strict=True))
        if deadline is not None:
            check(monotonic_ns()<deadline,'status timeout')
        return states

    def snapshot(self,chain):
        active=chain._state['validators']
        states=self.gather(self.names)
        for r,x in states.items():
            check(type(x) is dict and type(x.get('pid')) is int and type(x.get('height')) is int
                  and x['pid']==self.pids[r] and x['height']==chain.height and x.get('tip')==chain.tip
                  and x.get('active') is (r in active),'peer roster or convergence')
        return {r:[x['pid'],x['height'],x['tip'],x['active']] for r,x in states.items()}

    def wait(self,peers,height,label):
        pending=set(self.names)
        deadline=monotonic_ns()+100*NS
        def converged():
            self.row['polls']+=1
            start,cpu=monotonic_ns(),process_time_ns()
            states=self.gather(pending,deadline)
            self.row['pending_reads'][0]+=monotonic_ns()-start
            self.row['pending_reads'][1]+=process_time_ns()-cpu
            for r,s in states.items():
                if s.get('height',-1)>=height:
                    check(s.get('pid')==self.pids[r] and s['height']==height,'changed PID or advanced height')
                    pending.remove(r)
            self.row['retries']+=len(pending)
            return not pending
        peers.wait(converged,label)
        check(not pending,'incomplete status barrier')


def summarize(path,cell,rows,events,n,partial=False):
    stamps={}
    totals={k:[0,0] for k in PHASES}
    count=reads=polls=retries=0
    pending=[0,0]
    with path.open('rb') as f:
        for h,raw in enumerate(f,1):
            obs=loads(raw)
            check(h<=len(events) and obs['height']==h and obs['width']==cell['width'] and
                  obs['label']==events[h-1][0] and obs['complete'] is True and obs['errors']==0 and
                  obs['polls']>=1 and obs['reads']==2*n+obs['retries'] and obs['retries']>=0 and
                  set(obs['phases'])==set(PHASES),'invalid collector sample')
            for k,(wall,cpu) in obs['phases'].items():
                check(type(wall) is type(cpu) is int and min(wall,cpu)>=0,'bad phase stamp')
                totals[k][0]+=wall
                totals[k][1]+=cpu
            for i,t in enumerate(obs['pending_reads']):
                check(type(t) is int and 0<=t<=obs['phases']['pending'][i],'read outside convergence phase')
                pending[i]+=t
            check(len(obs['pending_reads'])==2,'missing status time')
            count+=1
            polls+=obs['polls']
            reads+=obs['reads']
            retries+=obs['retries']
            if obs['label']=='work':
                stamps[h]=obs
    check(count==len(events) or (partial and 0<count<len(events)),'missing phase records')
    segments=[]
    for r in rows:
        if partial and not r['heights']:
            continue
        h,=r['heights']
        x=stamps.pop(h)
        a,b,c,d,e=r['due_ns'],x['submitted_ns'],x['included_ns'],x['verified_ns'],r['final_ns']
        check(a<=r['sent_ns']<=b<=c<=d<=e and r['steps_ns']==[e] and
              x['tx']==r['txs'][0] and events[h-1][1][0]==len(segments),'wrong payment timing or binding')
        segments.append([b-a,c-b,d-c,e-d])
    check(not stamps and segments,'collector coverage')
    def stats(values):
        return dict(total_ns=sum(values),p50_ns=sorted(values)[ceil(len(values)*.5)-1],
                    p99_ns=sorted(values)[ceil(len(values)*.99)-1])
    return dict(width=cell['width'],events=count,polls=polls,reads=reads,retries=retries,errors=0,
                phase_wall_and_driver_cpu_ns=totals,pending_subset_wall_and_driver_cpu_ns=pending,
                latency={k:stats(v) for k,v in zip(('scheduled_to_submit','submit_to_observed_inclusion',
                         'inclusion_to_verified','verified_to_evidence'),zip(*segments),strict=True)})
