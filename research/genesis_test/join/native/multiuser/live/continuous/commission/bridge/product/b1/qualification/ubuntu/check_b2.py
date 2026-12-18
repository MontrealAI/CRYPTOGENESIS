"""Private TEST only. Does not open remote sockets or commission services."""
import argparse, hashlib, json, os, pathlib, platform, subprocess, tempfile, time
import urllib.request
from shutil import copyfile
from pathlib import Path


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('archive', type=Path)
    p.add_argument('independent_digest')
    a = p.parse_args()
    os.umask(0o077)
    host = platform.freedesktop_os_release()
    target = host['ID']=='ubuntu' and host['VERSION_ID']=='24.04' and platform.machine()=='x86_64'
    require(os.getuid()!=0 and target, 'Require unprivileged Ubuntu 24.04 x86-64')
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        pkg = base/'download.tar.gz'
        copyfile(a.archive, pkg)
        DIGEST=a.independent_digest
        require(hashlib.sha256(pkg.read_bytes()).hexdigest()==DIGEST,'Archive differs from independent build')
        subprocess.run(['tar','xzf',pkg],cwd=base,check=True)
        app=base/'B1'
        require(hashlib.sha256((app/'FILES.sha256').read_bytes()).hexdigest()=='f54078271eb8fa8714776fb7245a40fd6ae721e3141df060e367e3bb60342b16','Inventory changed')
        home=base/'operator'
        home.mkdir()
        env={'HOME':str(home),'PATH':'/usr/bin:/bin'}
        def run(*args):
            return subprocess.check_output(args,env=env,cwd=app,timeout=30)
        run('sha256sum','--quiet','-c','FILES.sha256')
        peer=run('./nodectl','init').decode().strip()
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for attempt in range(2):
            end=int(time.time())+10
            cmd=['./nodectl','start',peer,'39101','39103',str(end)]
            proc=subprocess.Popen(cmd,env=env,cwd=app,stdout=subprocess.PIPE)
            try:
                line=proc.stdout.readline()
                require(line and json.loads(line)['end']==end*1000,'Startup failed')
                with opener.open('http://127.0.0.1:39103/',timeout=2) as response:
                    title,payload=response.read(4096).split(b'\n',1)
                status=json.loads(payload)
                require(status==json.loads(line) and status['chain'] is None and
                        status['peers']==0 and status['relay'] is True,'Unexpected state')
                with opener.open('http://127.0.0.1:39103/ipfs/'+status['ipfs'],timeout=2) as response:
                    require(response.read(4096)==title,'Wrong IPFS block')
                if attempt:
                    run('./nodectl','stop')
                require(proc.wait(timeout=16)==0,'Stop failed')
                require(attempt or time.time()>=end,'Early exit')
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        rejected=subprocess.run(['./nodectl','start',peer,'39101','39103',str(int(time.time())+20)],
                                 cwd=app,env=env,capture_output=True,timeout=8)
        require(rejected.returncode!=0 and b'Window or ports' in rejected.stderr,'STOP bypass')
        print(json.dumps(dict(host=host['PRETTY_NAME'],sha256=DIGEST,independent_rebuild=True,
                              restart=True,expiry=True,stop=True,public=False)))
if __name__=='__main__':
    main()
