"""Fresh-process test of the staged relay on one public block with no signer attached."""
import hashlib
import json
import os
from pathlib import Path
import signal
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request
from urllib.error import HTTPError, URLError

BOOT = """
import sys
from pathlib import Path
kit, stage, scratch = map(Path,sys.argv[1:4])
sys.path[:0]=[str(stage/'commission/single_host'),str(kit/'lib')]
import private_service as service
service.KIT=kit
service.APP=stage
service.SPOOL=scratch/'spool'
service.STATE=scratch/'state'
del sys.argv[1:4]
service.main()
"""


def stage_check(kit, stage, public, temp):
    subprocess.run(['sha256sum','--quiet','-c','INVENTORY'],cwd=stage,check=True)
    os.environ['NO_PROXY']='localhost,127.0.0.1'
    spool=temp/'spool'
    out=spool/'out'
    for name in ('spool/out','spool/in','spool/tls','state'):
        (temp/name).mkdir(parents=True,mode=0o700)
    for name in ('site','origin'):
        (spool/name).write_text('https://localhost:8765\n')
    cert=spool/'tls/test.pem'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:3072','-nodes','-subj','/CN=localhost',
                    '-addext','subjectAltName=DNS:localhost','-days','1','-keyout',spool/'tls/test.key',
                    '-out',cert],check=True,stderr=subprocess.DEVNULL)
    first=json.loads((public/'feed').read_bytes())['entries'][0]
    pins=(public/'pins').read_bytes()
    (out/'pins').write_bytes(pins)
    (out/'feed').write_text(json.dumps(dict(online=0,closed=True,beat=0,until=0,renewal=None,
                                         pending=None,entries=[first])))
    root=first['cid']
    manifest=json.loads((public/root).read_bytes())
    for name in [root,manifest['profile'],*(manifest[k][0] for k in ('seals','receipts','checkpoints'))]:
        if not name.isalnum() or len(name)!=59:
            raise ValueError('Invalid content address')
        (out/name).write_bytes((public/name).read_bytes())
    room=subprocess.check_output([kit/'run','identity','https://localhost:8765'],
                                  env=dict(os.environ,JOIN_SPOOL=str(spool)),cwd=kit).decode().strip()
    (spool/'room').write_text(room)
    cmd=['/usr/bin/python3','-I','-B','-c',BOOT,kit,stage,temp]
    pin=subprocess.check_output([*cmd,'enroll-local',room,'12']).decode().strip()
    ctx=ssl.create_default_context(cafile=str(cert))
    def read(path,post=False):
        req=urllib.request.Request('https://localhost:8871/'+path,
            headers={'Origin':'https://localhost:8871'},method='POST' if post else 'GET')
        with urllib.request.urlopen(req,context=ctx,timeout=4) as res:
            return res.read()
    version=0
    for _ in range(2):
        process=subprocess.Popen([*cmd,'serve-local',pin])
        try:
            end=time.monotonic()+20
            while True:
                try:
                    trust=read('trust.json')
                    break
                except URLError:
                    if process.poll() is not None or time.monotonic()>end:
                        raise
                    time.sleep(.2)
            if hashlib.sha256(trust).hexdigest()!=pin:
                raise ValueError('Different trust')
            body=json.loads(read('routes.json'))['body']
            feed=json.loads(read('feed/'+room))
            if body['version']<=version or body['room']!=room or not feed['closed'] or feed['online']!=0:
                raise ValueError('Stale route or false liveness')
            version=body['version']
            try:
                read('turn/'+room,True)
            except HTTPError as e:
                if e.code!=503:
                    raise
            else:
                raise ValueError('Intake while offline')
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
            if process.wait(timeout=30)!=0:
                raise RuntimeError('Relay failed')
        print('Same room and trust, version',version,'closed feed, HTTP 503')


if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)!=4 or os.geteuid()==0:
        raise SystemExit('Use an ordinary account and KIT STAGE PUBLIC_OUTPUT')
    with tempfile.TemporaryDirectory() as d:
        stage_check(*map(Path,sys.argv[1:]), Path(d))
