"""One disposable serial TEST arm. Use batch.py for restart and host reservation."""
import ctypes
import os
from pathlib import Path
import resource
import secrets
import signal
import socket
import sys
from multiprocessing.connection import Connection
import time
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import (NS, PHASES, build, c, check, encode, leader, ledger, loads, native,
                    pin, placement, plan, schedule, seal_for, selected, validate, workload)
from project import project
from service import Node, Signer

now = time.monotonic_ns


def stats():
    def amount(source,field):
        return int(next(x.split()[1] for x in Path('/proc/self/'+source).read_text().splitlines()
                        if x.startswith(field+':')))
    return [time.process_time_ns(),amount('smaps_rollup','Pss')*1024,
            resource.getrusage(0).ru_inblock*512,resource.getrusage(0).ru_oublock*512]


def child_init(parent,keep):
    libc = ctypes.CDLL(None)
    check(libc.prctl(1,signal.SIGKILL,0,0,0)==0 and os.getppid()==parent,'lost supervisor')
    check(libc.prctl(4,0,0,0,0)==0,'process isolation')
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    for name in os.listdir('/proc/self/fd'):
        fd = int(name)
        if fd>2 and fd not in keep:
            try:
                os.close(fd)
            except OSError:
                pass


class Worker:
    """Inherited private socket pairs, framed JSON only, no object deserialization."""
    def __init__(self,cls,*args):
        parent = os.getpid()
        pairs = [socket.socketpair() for _ in range(2)]
        self.pid = os.fork()
        if self.pid==0:
            try:
                for a,b in pairs:
                    a.close()
                child_init(parent,{b.fileno() for _,b in pairs})
                worker = cls(*args)
                for _,b in pairs:
                    with Connection(b.detach()) as conn:
                        while True:
                            op,*fields = loads(conn.recv_bytes())
                            if op=='disconnect':
                                break
                            if op=='stop':
                                os._exit(0)
                            try:
                                reply = [True,stats() if op=='stats' else worker.call(op,*fields)]
                            except ValueError as error:
                                reply = [False,str(error)]
                            conn.send_bytes(encode(reply))
                os._exit(0)
            except BaseException:
                traceback.print_exc()
                os._exit(2)
        for a,b in pairs:
            b.close()
        self.link,self.spare = (Connection(a.detach()) for a,_ in pairs)
        self.bytes = 0
        self.alive = True

    def send(self,*args):
        raw = encode(args)
        self.bytes += len(raw)
        self.link.send_bytes(raw)

    def read(self,refuse=None):
        check(self.link.poll(120),'worker response timeout')
        raw = self.link.recv_bytes()
        self.bytes += len(raw)
        ok,item = loads(raw)
        if refuse:
            check(not ok and item==refuse, f'unexpected response to refusal probe: {str(item)[:100]}')
        else:
            check(ok,str(item)[:200] if not ok else 'request failed')
        return item

    def call(self,*args,refuse=None):
        self.send(*args)
        return self.read(refuse)

    def reconnect(self):
        self.send('disconnect')
        self.link.close()
        self.link,self.spare = self.spare,None
        return self.call('reopen')

    def stop(self,strict=True):
        if self.alive:
            os.kill(self.pid,signal.SIGKILL)
            _,status = os.waitpid(self.pid,0)
            self.alive = False
            self.link.close()
            if self.spare:
                self.spare.close()
            check(not strict or os.waitstatus_to_exitcode(status)==-signal.SIGKILL,'unexpected worker death')


def fan(group,*args):
    for w in group:
        w.send(*args)
    return [w.read() for w in group]


def usage(root,workers):
    sample = [stats(),*fan(workers,'stats')]
    cpu,pss,wchar,writes = map(sum,zip(*sample))
    return dict(cpu=cpu,pss=pss,device_read=wchar,device_write=writes,
                allocated=sum(i.stat().st_blocks*512 for i in root.rglob('*') if i.is_file()),
                ipc=sum(w.bytes for w in workers),ns=now())


def sync(path,record):
    with path.open('xb') as f:
        f.write(encode(record)+b'\n')
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent,os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Arm:
    def __init__(self,root,p,kind,repeat):
        self.root,self.p = root,validate(p)
        self.work,self.out = root/'work',root/'public'
        self.routes = p['routes']
        self.kind,self.repeat = kind,repeat
        self.rows,self.window = workload(kind,repeat)
        self.events = list(schedule(p,self.rows))
        self.nodes,self.signers,self.all = [],[],[]
        self.secrets = [secrets.token_bytes(32) for _ in p['nodes']]
        self.fault = {}
        self.dropped = {k:0 for k in ('cpu','device_read','device_write','ipc')}
        self.samples = []

    def guard(self):
        check(not any((d/'STOP').exists() for d in (self.root,*list(self.root.parents)[:2])), 'operator stop')
        free = os.statvfs(self.root)
        available = int(next(x.split()[1] for x in Path('/proc/meminfo').read_text().splitlines()
                             if x.startswith('MemAvailable:')))*1024
        check(free.f_bavail*free.f_frsize>self.floor_disk and available>self.floor_ram,'host headroom')

    def sample(self):
        self.guard()
        result = usage(self.root,self.signers+self.nodes)
        for k,v in self.dropped.items():
            result[k]+=v
        self.samples.append(result)
        return result

    def start(self,cls,*args):
        w = Worker(cls,*args)
        self.all.append(w)
        return w

    def setup(self):
        p,work = self.p,self.work
        for i in range(len(p['workers'])):
            self.signers.append(self.start(Signer,i,work,[r for r,a in self.routes.items() if a[1]==i]))
        pubs = fan(self.signers,'public')
        self.policies = {r:pubs[i][r] for r,(_,i) in sorted(self.routes.items())}
        def approve(role,*args):
            return self.signers[self.routes[role][1]].call('approve',role,*args)
        # Dispose of actor and governor material before any verifying node exists.
        parent = os.getpid()
        pid = os.fork()
        if pid==0:
            try:
                child_init(parent,{s.link.fileno() for s in self.signers})
                project(work,p,self.rows,self.policies,approve)
                os._exit(0)
            except BaseException:
                traceback.print_exc()
                os._exit(2)
        _,status,rusage = os.wait4(pid,0)
        check(status==0,'intent projection failed')
        self.project_cpu = round((rusage.ru_utime+rusage.ru_stime)*NS)
        self.genesis = c.read(work/'genesis')
        self.duties = [[] for _ in self.signers]
        for h in range(1,len(self.events)+1):
            intent = c.read(work/f'intent-{h}')
            a,roles = intent['anchor'],intent['roles']
            if h==1:
                self.chain = a['chain_id']
            for i in {self.routes[r][1] for r in roles}:
                self.duties[i].append([h,a,ledger.block_id(intent['body']),roles])
        for i,s in enumerate(self.signers):
            tickets = {str(j):self.secrets[j].hex() for j,x in self.routes.values() if x==i}
            s.send('bind',self.policies,self.routes,tickets,self.duties[i],self.chain)
        self.binding = [s.read() for s in self.signers]
        for i,secret in enumerate(self.secrets):
            self.nodes.append(self.start(Node,i,work,secret))
        self.initial = fan(self.nodes,'status')
        for w,x in zip(self.nodes,self.initial,strict=True):
            check(x[1:]==[w.pid,0,self.chain],'node launch')
        check([a[0] for a in self.binding]==[s.pid for s in self.signers],'signer launch')

    def block(self,h,inject):
        item = c.read(self.work/f'intent-{h}')
        body,a,members = item['body'],item['anchor'],item['roles']
        tip = ledger.block_id(body)
        head = leader(members,0,h)
        subset = selected(members,h)
        votes = {phase:{} for phase in PHASES}
        live = list(range(len(self.nodes)))
        permits = {}
        def prepare(indices):
            for i,result in zip(indices,fan([self.nodes[i] for i in indices],'prepare',h),strict=True):
                state,permits[str(i)] = result
                check(state==[i,self.nodes[i].pid,h-1,a['parent']],'wrong verifying node')
        def group(roles):
            groups = {}
            for role in roles:
                groups.setdefault(self.routes[role][1],[]).append(role)
            return groups
        def request(kind,prior,roles):
            groups = group(roles)
            for i,rs in groups.items():
                self.signers[i].send('sign',h,kind,tip,permits,prior,rs)
            for i,rs in groups.items():
                reply = self.signers[i].read()
                check(sorted(reply)==sorted(rs),'wrong duty reply')
                for r,pair in reply.items():
                    check(pair==votes[kind].get(r,pair),'repeat signed differently')
                    votes[kind][r] = pair
        if inject:
            check(self.p['n']==len(members),'full-roster fault drill required')
            start = now()
            down = []
            eligible = members
            while len(eligible)>=len(subset):
                i = live.pop()
                old = self.nodes[i]
                cpu,_,wc,wr = old.call('stats')
                for k,v in zip(self.dropped,(cpu,wc,wr,old.bytes),strict=True):
                    self.dropped[k]+=v
                old.stop()
                down.append(i)
                eligible = [r for r in members if self.routes[r][0] in live]
            prepare(live)
            probes = []
            for r in members:
                if self.routes[r][0] not in down:
                    continue
                probes.append(self.signers[self.routes[r][1]].call('sign',h,'prevote',tip,
                              permits,{},[r],refuse='no verifying node'))
            if head in eligible:
                request('proposal',{},[head])
                request('prevote',votes['proposal'],eligible)
                r = eligible[0]
                probes.append(self.signers[self.routes[r][1]].call('sign',h,'precommit',tip,permits,
                              votes['prevote'],[r],refuse='exact quorum required'))
            frozen = fan([self.nodes[i] for i in live],'status')
            check(all(row[2:]==[h-1,a['parent']] for row in frozen) and
                  not (self.work/f'seal-{h}').exists(),'advanced without quorum')
            self.fault = dict(height=h,down=down,available=eligible,prevoted=sorted(votes['prevote']),
                              halted=frozen,refusals=probes,halt_ns=now()-start)
            for i in down:
                self.nodes[i] = self.start(Node,i,self.work,self.secrets[i])
            self.fault['rejoined'] = fan([self.nodes[i] for i in down],'status')
            self.fault['restart_ns'] = now()-start-self.fault['halt_ns']
            # Rejoined nodes must install the just-recovered certificate too.
            live=list(range(len(self.nodes)))
        loss = self.kind=='loss' and h==6
        absent = []
        voters = members
        if loss:
            check(self.p==placement(25,5,25) and head==members[5],'fixed loss arm only')
            down=live.pop()
            old=self.nodes[down]
            start=now()
            cpu,_,wc,wr=old.call('stats')
            for k,v in zip(self.dropped,(cpu,wc,wr,old.bytes),strict=True):
                self.dropped[k]+=v
            old.stop()
            absent=[r for r in members if self.routes[r][0]==down]
            voters=[r for r in members if r not in absent]
            from common import survivors
            subset=survivors(members,h,absent)
            self.fault=dict(height=h,down=down,old_pid=old.pid,absent=absent,denied={})
            prepare(live)
            for r in absent:
                self.fault['denied'][r]=self.signers[self.routes[r][1]].call(
                    'sign',h,'prevote',tip,permits,{},[r],refuse='no verifying node')
        else:
            prepare(range(len(self.nodes)))
        if inject:
            # Isolate routing dependence for every seat, including nodes that stayed up.
            self.fault['withheld'] = {r:self.signers[self.routes[r][1]].call(
                'sign',h,'prevote',tip,{k:v for k,v in permits.items() if k!=str(self.routes[r][0])},
                {},[r],refuse='no verifying node') for r in members}
        if not votes['proposal']:
            request('proposal',{},[head])
        request('prevote',votes['proposal'],[r for r in voters if r not in votes['prevote']])
        prevotes = {r:votes['prevote'][r] for r in subset}
        request('precommit',prevotes,voters)
        if inject:
            worker = self.signers[self.routes[head][1]]
            old = worker.call('inventory')
            check(worker.reconnect()==old,'reconnect lost duty')
            request('precommit',prevotes,[head])
            self.fault['retry'] = [head,pin(votes['precommit'][head])]
            self.fault['conflict'] = worker.call('sign',h,'precommit','wrong',permits,prevotes,
                                                  [head],refuse='unapproved commitment')
        request('application',{r:votes['precommit'][r] for r in subset},voters)
        seal = seal_for(a,body,votes,members,absent)
        sync(self.work/f'seal-{h}',seal)
        self.included=now()
        states = fan([self.nodes[i] for i in live],'install',h,pin(seal))
        self.verified=now()
        if loss:
            check(len(states)==4 and all(s[2:]==[h,tip] for s in states),'no progress during loss')
            self.fault.update(online=states.copy(),commit_ns=now()-start,closed={},stale={})
            for r in absent:
                w=self.signers[self.routes[r][1]]
                self.fault['closed'][r]=w.call('catchup',h,r)
                self.fault['stale'][r]=w.call('sign',h,'application',tip,permits,{},[r],
                                             refuse='stale or foreign duty')
            node=self.nodes[down]=self.start(Node,down,self.work,self.secrets[down])
            self.fault['restart']=node.call('status')
            check(self.fault['restart']==[down,node.pid,h-1,a['parent']],'stale restart')
            node.call('prepare',h)
            states.append(node.call('install',h,pin(seal)))
            self.fault['recovery_ns']=now()-start
        check(states==[[i,node.pid,h,tip] for i,node in enumerate(self.nodes)],'replica divergence')
        for i,roles in group(voters).items():
            self.signers[i].call('accepted',h,roles)
        if inject:
            self.fault['stale'] = worker.call('sign',h,'application',tip,permits,{},
                                                [head],refuse='stale or foreign duty')
            self.fault['recovery_ns'] = now()-start
        return dict(body=body,anchor=a,votes=votes,states=states,
                    included=subset,workers={r:self.signers[self.routes[r][1]].pid for r in voters})

    def run(self,phase=None):
        cpu_start = time.process_time_ns()
        start = now()
        self.work.mkdir(mode=0o700)
        self.out.mkdir(mode=0o700)
        b = build()
        self.setup()
        sync(self.out/'launch.json',dict(build=b,placement=self.p,kind=self.kind,repeat=self.repeat,
            genesis=self.genesis,policies=self.policies,initial=self.initial,signers=self.binding,
            host=__import__('platform').freedesktop_os_release()['ID'],cpus=sorted(os.sched_getaffinity(0)),
            sites=1,trace=pin(self.rows),window=self.window))
        if phase:
            phase('idle')
            time.sleep(64)
        zero = None
        timings = [[] for _ in self.rows]
        with (self.out/'blocks.jsonl').open('xb') as tape:
            for h,(label,data) in enumerate(self.events,1):
                self.guard()
                if label=='work':
                    i,step = data
                    if zero is None:
                        baseline = self.sample()
                        if phase:
                            phase('service')
                        zero = now()
                        if phase:
                            from threading import Timer
                            self.timer=Timer(self.window,phase,args=('drain',))
                            self.timer.start()
                    row = self.rows[i]
                    time.sleep(max(0,(zero+row['due_ns']-now())/NS))
                    sent = now()-zero
                if zero:
                    check(now()-zero<(self.window+300)*NS,'drain deadline')
                record = self.block(h,self.kind=='fault' and h==3)
                if label=='work':
                    stamp = now()-zero
                    delivery = plan.deliver(row) if step[1]=='job_commission' and row['kind']=='paid' else 0
                    timings[i].append([h,sent,stamp,delivery,self.included-zero,self.verified-zero])
                tape.write(encode(record)+b'\n')
                tape.flush()
                if zero:
                    self.sample()
            os.fsync(tape.fileno())
            time.sleep(max(0,self.window-(now()-zero)/NS))
        end = self.sample()
        if phase:
            self.timer.join()
            phase('readback')
        inventories = fan(self.signers,'inventory')
        sync(self.out/'finish.json',dict(timings=timings,journals=inventories,fault=self.fault,
             setup_ns=zero-start,setup_cpu_ns=baseline['cpu']+self.project_cpu-cpu_start,service_ns=end['ns']-zero,
             samples=self.samples))
        print('DONE',self.root.name,round((now()-start)/NS,3),flush=True)


def execute(root,p,kind,repeat,ram_floor,disk_floor,phase=None):
    arm = Arm(root,p,kind,repeat)
    arm.floor_ram,arm.floor_disk = ram_floor,disk_floor
    arm.guard()
    try:
        arm.run(phase)
    finally:
        if hasattr(arm,'timer'):
            arm.timer.cancel()
            arm.timer.join()
        for w in reversed(arm.all):
            if w.alive:
                w.stop(strict=False)
