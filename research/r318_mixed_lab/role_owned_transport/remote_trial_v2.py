"""Research successor: distinct role-owned durable keys, authenticated stdio carrier.
LOCAL fixture uses separate processes on one host; SSH carrier is not field qualified.
No private key travels to the coordinator. No public network or financial authority.
"""
import os,sys,subprocess,tempfile,select,json,time
from pathlib import Path
from cryptogenesis import codec,wallet
from omega318 import model as m, exercise as e
from mixed_r318 import Trial
from transport_lab import SEATS,WITNESSES,need,verify_roster,claim
import launch_role_rehearsal as rehearsal

class Channel:
    def __init__(self, name, home, edition):
        self.name=name
        self.home=home
        self.edition=edition
        self.p=None
        self.start()
    def start(self):
        need(self.p is None,'DOUBLE_PROCESS')
        self.p=subprocess.Popen([sys.executable,'-B',str(Path(__file__).with_name('remote_role_v2.py')),self.name,str(self.home),self.edition],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    def call(self,op,**kwargs):
        need(self.p is not None and self.p.poll() is None,'PROCESS_NOT_RUNNING')
        self.p.stdin.write(codec.canonical(dict(op=op,**kwargs))+b'\n')
        self.p.stdin.flush()
        need(select.select([self.p.stdout],[],[],180)[0],'RESPONSE_TIMEOUT')
        answer=codec.loads(self.p.stdout.readline(codec.MAX_BYTES+2))
        need(answer['ok'],answer.get('error','ROLE_REFUSAL'))
        return answer['result']
    def stop(self,crash=False):
        if self.p is None:return
        if crash: self.p.kill()
        elif self.p.poll() is None: self.call('quit')
        self.p.wait(timeout=30);self.p.stdin.close();self.p.stdout.close();self.p=None

class IndependentRoleTrial(rehearsal.RoleTrial):
    def __init__(self,root,edition,client_dir):
        self.client_dir=client_dir
        self.channels={}
        self.remote_policies={}
        self.links={}
        self.observations=[]
        self.role_root=Path(tempfile.mkdtemp(prefix='isolated-role-homes-'))
        self.role_root.chmod(0o700)
        try:
            for n in (*SEATS,*WITNESSES):
                self.channels[n]=Channel(n,self.role_root/n,edition)
                self.remote_policies[n]=self.channels[n].call('policy')
            Trial.__init__(self,root,edition)
            self.bound=dict(envelope=e.read(root/'origin'),edition=self.edition,origin=self.origin)
            instrument=dict(schema='R318-disposable-loopback/1',origin=self.origin,policies={n:self.remote_policies[n] for n in WITNESSES})
            signatures={n:self.channels[n].call('roster-sign',bound=self.bound,instrument=instrument) for n in (*SEATS,*WITNESSES)}
            self.roster=dict(instrument=instrument,validators={n:signatures[n] for n in SEATS},witnesses={n:signatures[n] for n in WITNESSES})
            self.roster_pin=verify_roster(self.ledger,self.roster)
            (root/'witness-roster').write_bytes(codec.canonical(self.roster))
            for n in self.channels:
                need(self.channels[n].call('bind',bound=self.bound,roster=self.roster)==claim(self.ledger,self.roster_pin),'INITIAL_REMOTE_HEAD')
                self.links[n]=True
            need(not set(self.keys).intersection((*SEATS,*WITNESSES)),'COORDINATOR_HAS_ROLE_KEYS')
            self.observations.append('7 role-only dual-PQ keys generated and held outside coordinator key dictionary')
        except BaseException:
            self.close();raise
    def new(self,n,version=1):
        if n in self.remote_policies:
            need(version==1,'UNSUPPORTED_ROLE_VERSION');return self.remote_policies[n]
        return super().new(n,version)
    def approve(self,b,names):
        return {n:self.channels[n].call('seal',instrument=b) if n in SEATS else wallet.sign_message(self.crypto,self.keys[n],m.message(n,b)) for n in names}
    def request(self,name,op,**payload):
        need(name in self.links,'PROCESS_NOT_RUNNING');return self.channels[name].call(op,**payload)
    def start(self,name):
        need(name not in self.links,'DUPLICATE_PROCESS')
        self.channels[name].start()
        self.channels[name].call('bind',bound=self.bound,roster=self.roster)
        self.links[name]=True
    def stop(self,name,crash=False):
        self.channels[name].stop(crash);self.links.pop(name,None)
    def close(self):
        for n,c in self.channels.items():
            try:c.stop()
            except Exception:
                if c.p is not None:c.stop(True)
        self.links.clear()
        import shutil
        shutil.rmtree(self.role_root,ignore_errors=True)

if __name__=='__main__':
    rehearsal.RoleTrial=IndependentRoleTrial
    rehearsal.main(Path(sys.argv[1]),Path(sys.argv[2]))
