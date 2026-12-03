"""Run the same conventional solver as a persistent, ordinary authenticated service."""
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import os
from tempfile import TemporaryDirectory
import time
import json
from .common import HERE, canonical, data, require
from .runner import isolated_command


class WarmService:
    def __init__(self):
        self.scratch=TemporaryDirectory(prefix='r01-ordinary-');td=Path(self.scratch.name);self.start=time.perf_counter_ns()
        cmd,env,_,_=isolated_command(td,HERE/'warm_worker.py',[HERE/'conventional.py']);self.log=(td/'service.log').open('w+b')
        def limits():
            resource.setrlimit(resource.RLIMIT_AS,(2**30,2**30));resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        self.proc=subprocess.Popen(cmd+['--serve'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,env=env,preexec_fn=limits,start_new_session=True)
        self.selector=selectors.DefaultSelector();self.selector.register(self.proc.stdout,selectors.EVENT_READ)
        toy=data(HERE/'example.json');toy['receivers'][0]['have']=[t['id'] for t in toy['targets']]
        result,_=self.query(toy);require(result=={'status':'complete','requests':[]},'ordinary reusable process failed cold authentication')
        self.setup_ns=time.perf_counter_ns()-self.start;self.cases_seen=set()

    def query(self,case):
        t=time.perf_counter_ns();self.proc.stdin.write(canonical(case));self.proc.stdin.flush()
        require(bool(self.selector.select(30)),'ordinary service exceeded per-case deadline')
        line=self.proc.stdout.readline();require(line,'ordinary service exited');result=json.loads(line);require('error' not in result,'ordinary optimizer exception: '+str(result.get('error')))
        plan=result.pop('plan');return plan,{**result,'total_observed_ns':time.perf_counter_ns()-t,'process_ns':time.perf_counter_ns()-t,'mode':'ordinary-persistent-authenticated-range-index','logical_cpu':1,'memory_cap_bytes':2**30}

    def run_once(self,case):
        require(case['case_id'] not in self.cases_seen,'protected order previously seen in this independent repetition');self.cases_seen.add(case['case_id']);return self.query(case)

    def close(self):
        self.proc.stdin.close()
        try:self.proc.wait(4)
        except subprocess.TimeoutExpired:os.killpg(self.proc.pid,signal.SIGKILL);self.proc.wait()
        self.proc.stdout.close();self.selector.close();self.log.close();self.scratch.cleanup()
