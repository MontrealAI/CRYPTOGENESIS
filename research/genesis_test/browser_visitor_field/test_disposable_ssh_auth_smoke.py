import os, pathlib, pwd, shutil, socket, subprocess,time,tempfile,concurrent.futures
need=lambda q: q or (_ for _ in ()).throw(RuntimeError("isolated ssh pretest failed"))
ssh=shutil.which("ssh"); keygen=shutil.which("ssh-keygen"); sshd="/usr/sbin/sshd"
need(ssh and keygen and os.access(sshd,os.X_OK) and os.geteuid()!=0)
owner=pwd.getpwuid(os.geteuid()).pw_name
with tempfile.TemporaryDirectory(prefix="pending-disposable-ssh-") as tmp:
 p=pathlib.Path(tmp)
 servers=[]
 def run(argv,**kw):
  return subprocess.run(argv,check=True,capture_output=True,timeout=10,stdin=subprocess.DEVNULL,**kw)
 def prep(i):
  d=p/str(i);d.mkdir(mode=0o700)
  for k in ("host","client","wrong"):
   run([keygen,"-q","-t","ed25519","-N","","-f",str(d/k)])
  auth=d/"auth";auth.write_bytes((d/"client.pub").read_bytes());auth.chmod(0o600)
  with socket.socket() as s:
   s.bind(("127.0.0.1",0));port=s.getsockname()[1]
  conf=d/"sshd_config"
  conf.write_text("\n".join([
   "ListenAddress 127.0.0.1",f"Port {port}",f"HostKey {d/'host'}",f"PidFile {d/'pid'}",
   f"AuthorizedKeysFile {auth}",f"AllowUsers {owner}","PubkeyAuthentication yes",
   "PasswordAuthentication no","KbdInteractiveAuthentication no","UsePAM no","StrictModes yes",
   "PermitRootLogin no","DisableForwarding yes","PermitTTY no","ForceCommand /usr/bin/cat","LogLevel ERROR"
  ])+"\n")
  run([sshd,"-t","-f",str(conf)])
  f=(d/"log").open("wb")
  s=subprocess.Popen([sshd,"-D","-e","-f",str(conf)],stdin=subprocess.DEVNULL,stdout=f,stderr=f)
  servers.append((s,f))
  for _ in range(50):
   need(s.poll() is None)
   try:
    with socket.create_connection(("127.0.0.1",port),timeout=.2):break
   except OSError:time.sleep(.02)
  else:need(False)
  for filename,key in (("good","host"),("bad","wrong")):
   (d/filename).write_text(f"[127.0.0.1]:{port} "+(" ".join((d/(key+".pub")).read_text().split()[:2]))+"\n")
  return d,port
 def attempt(item):
  i,d,port=item
  payload=(i.to_bytes(4,"big")+bytes(range(256))*129)
  def call(hosts,key):
   return subprocess.run([ssh,"-F","/dev/null","-T","-p",str(port),"-o","BatchMode=yes",
    "-o","ConnectionAttempts=1","-o","StrictHostKeyChecking=yes","-o","UpdateHostKeys=no",
    "-o","IdentitiesOnly=yes","-o","GlobalKnownHostsFile=/dev/null","-o",f"UserKnownHostsFile={d/hosts}",
    "-i",str(d/key),f"{owner}@127.0.0.1"],
    input=payload,capture_output=True,timeout=8)
  ok=call("good","client");wronghost=call("bad","client");wrongclient=call("good","wrong")
  if ok.returncode!=0:
   raise RuntimeError("expected local authentication failed: "+ok.stderr.decode(errors="replace")[-500:])
  need(ok.stdout==payload
    and wronghost.returncode!=0 and b"Host key verification failed" in wronghost.stderr and not wronghost.stdout
    and wrongclient.returncode!=0 and b"Permission denied" in wrongclient.stderr and not wrongclient.stdout)
 try:
  args=[(i,*prep(i)) for i in range(4)]
  with concurrent.futures.ThreadPoolExecutor(4) as pool:list(pool.map(attempt,args))
  print("PASS four strict independently pinned local SSH binary stdio streams; wrong host key and wrong client key refused")
 finally:
  for s,f in servers:
   if s.poll() is None:s.terminate()
   try:s.wait(timeout=4)
   except subprocess.TimeoutExpired:s.kill();s.wait()
   f.close()
