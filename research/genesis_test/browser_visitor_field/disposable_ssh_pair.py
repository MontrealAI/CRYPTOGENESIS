"""Disposable local SSH fixture wrapper; no external host interface."""
from pathlib import Path
import os,pwd,secrets,shlex,shutil,socket,subprocess,sys,tempfile,time

RELAY=r"""
import os,socket,sys,threading
s=socket.socket(socket.AF_INET)
s.connect(("127.0.0.1",int(sys.argv[1])))
with open(sys.argv[2],"rb") as f:s.sendall(f.read())
def pump():
 try:
  while True:
   b=os.read(0,65536)
   if not b:break
   s.sendall(b)
 except (BrokenPipeError,ConnectionResetError):pass
 finally:
  try:s.shutdown(socket.SHUT_WR)
  except OSError:pass
t=threading.Thread(target=pump,daemon=True);t.start()
try:
 while True:
  b=s.recv(65536)
  if not b:break
  v=memoryview(b)
  while v:v=v[os.write(1,v):]
finally:s.close()
"""
def checked(argv):
    return subprocess.run(argv,check=True,capture_output=True,timeout=10,stdin=subprocess.DEVNULL)

class Pair:
    def __init__(self,d):
        self.d=Path(d)
        self.srv=None;self.proc=None;self.log=None;self.listener=None;self.authdir=None
        self.sshd="/usr/sbin/sshd"
        self.ssh=shutil.which("ssh")
        self.keygen=shutil.which("ssh-keygen")
        account=pwd.getpwuid(os.geteuid())
        self.user=account.pw_name
        self.home=Path(account.pw_dir).resolve(strict=True)
        home=self.home.stat()
        assert self.home.is_dir() and home.st_uid==os.geteuid() and not home.st_mode & 0o022
        assert os.geteuid()!=0 and self.ssh and self.keygen and os.access(self.sshd,os.X_OK)
        self.d.mkdir(mode=0o700)
        try:
            for n in ("host","client","wrong"):
                checked([self.keygen,"-q","-t","ed25519","-N","","-f",str(self.d/n)])
            # StrictModes checks each ancestor up to the real account home
            # or /. An authorized key anywhere under the world-writable
            # /tmp fails even when the immediate fixture directory is 0700.
            # Keep only the disposable public authorization file in a new
            # private subdirectory of the real home. Never read or write .ssh.
            self.authdir=tempfile.TemporaryDirectory(prefix=".sovereign-test-ssh-",dir=self.home)
            authorized=Path(self.authdir.name)/"authorized"
            fd=os.open(authorized,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as f:f.write((self.d/"client.pub").read_bytes())
            self.listener=socket.socket(socket.AF_INET)
            self.listener.bind(("127.0.0.1",0))
            self.listener.listen(1)
            self.listener.settimeout(12)
            self.token=secrets.token_bytes(32)
            tokenfile=self.d/"relay.token"
            fd=os.open(tokenfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as f:f.write(self.token)
            with socket.socket() as s:
                s.bind(("127.0.0.1",0));self.port=s.getsockname()[1]
            route=str(self.d/"relay.py")
            Path(route).write_text(RELAY)
            fixed=shlex.join([sys.executable,"-ISB",route,str(self.listener.getsockname()[1]),str(tokenfile)])
            conf=self.d/"sshd_config"
            conf.write_text("\n".join([
                "ListenAddress 127.0.0.1",f"Port {self.port}",f"HostKey {self.d/'host'}",
                f"PidFile {self.d/'daemon.pid'}",f"AuthorizedKeysFile {authorized}",
                f"AllowUsers {self.user}","PubkeyAuthentication yes","PasswordAuthentication no",
                "KbdInteractiveAuthentication no","UsePAM no","StrictModes yes","PermitRootLogin no",
                "DisableForwarding yes","PermitTTY no",f"ForceCommand {fixed}","LogLevel ERROR"
            ])+"\n")
            for filename,key in (("good","host"),("bad","wrong")):
                (self.d/filename).write_text(f"[127.0.0.1]:{self.port} "+(" ".join((self.d/(key+".pub")).read_text().split()[:2]))+"\n")
            checked([self.sshd,"-t","-f",str(conf)])
            self.log=(self.d/"sshd.stderr").open("wb")
            self.srv=subprocess.Popen([self.sshd,"-D","-e","-f",str(conf)],stdin=subprocess.DEVNULL,stdout=self.log,stderr=self.log)
            for _ in range(50):
                assert self.srv.poll() is None
                try:
                    with socket.create_connection(("127.0.0.1",self.port),timeout=.2):break
                except OSError:time.sleep(.02)
            else:raise AssertionError("disposable SSH did not bind")
            for host,key,err in [("bad","client",b"Host key verification failed"),("good","wrong",b"Permission denied")]:
                p=subprocess.run(self.args(host,key),capture_output=True,input=b"",timeout=8)
                assert p.returncode and err in p.stderr and not p.stdout
        except BaseException:
            self.stop()
            raise

    def args(self,host,key):
        return [self.ssh,"-F","/dev/null","-T","-p",str(self.port),"-o","BatchMode=yes",
                "-o","ConnectionAttempts=1","-o","StrictHostKeyChecking=yes","-o","UpdateHostKeys=no",
                "-o","IdentitiesOnly=yes","-o","GlobalKnownHostsFile=/dev/null","-o",
                f"UserKnownHostsFile={self.d/host}","-i",str(self.d/key),f"{self.user}@127.0.0.1"]

    def connect(self):
        self.proc=subprocess.Popen(self.args("good","client"),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        return self.proc.stdout.fileno(),self.proc.stdin.fileno()

    def close_transport(self):
        assert self.proc is not None
        self.proc.stdin.close()
        assert self.proc.wait(timeout=5)==0,self.proc.stderr.read().decode(errors="replace")[-500:]
        self.proc.stdout.close();self.proc.stderr.close()

    def stop(self):
        if self.listener is not None:self.listener.close()
        for p in (self.proc,self.srv):
            if p is None:continue
            if p.poll() is None:p.terminate()
            try:p.wait(timeout=4)
            except subprocess.TimeoutExpired:p.kill();p.wait()
        if self.log is not None:self.log.close()
        if self.authdir is not None:
            self.authdir.cleanup();self.authdir=None
