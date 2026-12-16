"""Root-owned deploy hook for the site's existing approved certificate renewal service.

Accept public PEM only. No ACME account, DNS, payment, credentials, network calls
or signing here. Rotation of the underlying key needs a fresh operator decision.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit


def check(ok):
    if not ok:
        raise ValueError('refused certificate update')


def read(path):
    check(path.is_file() and path.stat().st_size<=131072)
    check(path.stat().st_uid==0 and not path.stat().st_mode & 0o022)
    return path.read_bytes()


def atom(path,raw):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(raw)
        f.flush()
        os.fchmod(f.fileno(),0o644)
        os.fsync(f.fileno())
    try:
        os.replace(tmp,path)
        fd=os.open(path.parent,os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        tmp.unlink(missing_ok=True)


def public(raw):
    return subprocess.check_output(['/usr/bin/openssl','x509','-pubkey','-noout'],input=raw,timeout=10)


def validate(raw,prior,host,ca=None):
    pattern=rb'-----BEGIN CERTIFICATE-----[A-Za-z0-9+/=\r\n]+-----END CERTIFICATE-----\s*'
    check(re.fullmatch(b'(?:'+pattern+b')+',raw))
    check(public(raw)==public(prior))
    leaf=re.match(pattern,raw).group()
    with tempfile.TemporaryDirectory() as tmp:
        bundle=Path(tmp)/'chain.pem'
        bundle.write_bytes(raw)
        opts=['-CAfile',str(ca)] if ca else []
        subprocess.run(['/usr/bin/openssl','verify',*opts,'-purpose','sslserver','-verify_hostname',
                        host,'-untrusted',str(bundle)],input=leaf,check=True,timeout=10,stdout=subprocess.DEVNULL)
    def deadline(cert):
        text=subprocess.check_output(['/usr/bin/openssl','x509','-enddate','-noout'],input=cert,timeout=10)
        import ssl
        return ssl.cert_time_to_seconds(text.decode().strip().split('=',1)[1])
    check(deadline(raw)>deadline(prior))


def deploy(root,source):
    check(os.getuid()==0 and root.resolve()==root and root.stat().st_uid==0 and not root.stat().st_mode & 0o022)
    approval=read(root/'approval.json')
    a=json.loads(approval)
    check(a['scope']=='TEST-wallet-https-v1' and a['managed'] is True and a['approved'] is True
          and a['from']<=time.time()<a['until'])
    host=urlsplit(a['gateway']).hostname
    check(host and re.fullmatch('[a-z0-9.-]+',host))
    cert=root/'fullchain.pem'
    prior=read(cert)
    new=read(source)
    if prior==new:
        return
    validate(new,prior,host)
    check(read(root/'approval.json')==approval and read(cert)==prior)
    record=dict(approval=sha256(approval).hexdigest(),certificate=sha256(new).hexdigest())
    atom(root/'renewal.json',json.dumps(record,sort_keys=True).encode())
    atom(cert,new)


if __name__=='__main__':
    deploy(Path('/etc/omega-gateway'),Path(sys.argv[1]))
