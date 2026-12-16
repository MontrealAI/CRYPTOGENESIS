"""Local TLS rollover and approval-scoped operator intent. No service is installed."""
import os
from pathlib import Path
from subprocess import check_call, CalledProcessError, DEVNULL
from tempfile import TemporaryDirectory
from unittest.mock import patch
import time

import control
import gateway
from engine import codec, require
from renew import validate
from test_node import fail


def exercise(root):
    def run(*cmd):
        check_call(['openssl',*cmd],cwd=root,stderr=DEVNULL)
    run('req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256','-nodes',
        '-days','6','-subj','/CN=TEST root','-keyout','ca.key','-out','ca.pem')
    (root/'ext').write_text('subjectAltName=DNS:gateway.invalid\nextendedKeyUsage=serverAuth\n')
    def issue(key,days):
        run('req','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256','-nodes',
            '-subj','/CN=gateway.invalid','-keyout',key+'.key','-out',key+'.csr')
        return renew(key,days)
    def renew(key,days):
        run('x509','-req','-in',key+'.csr','-CA','ca.pem','-CAkey','ca.key',
            '-CAcreateserial','-days',str(days),'-extfile','ext','-out',key+'.pem')
        return (root/(key+'.pem')).read_bytes()
    old=issue('edge',1)
    new=renew('edge',3)
    other=issue('other',4)
    def verify(raw,host='gateway.invalid'):
        validate(raw,old,host,root/'ca.pem')
    verify(new)
    fail('different TLS key',lambda:verify(other))
    fail('unchanged TLS expiry',lambda:verify(old))
    fail('different TLS name',lambda:verify(new,'unapproved.invalid'),(CalledProcessError,ValueError))
    fail('mixed material',lambda:verify(new+b'unrelated'))
    enabled=[]
    answer=dict(state='off',approval='a'*64,managed=True)
    def request(action='status',state=None,approval=None):
        if action=='enable':
            require(approval==answer['approval'],'approval')
            enabled.append(approval)
        return answer
    with patch.object(control,'HOME',root),patch.object(gateway,'request',request):
        control.write(root/'status.json',codec.canonical({'stage':'following','updated':int(time.time())}))
        gateway.resume(root)
        require(not enabled,'default active')
        gateway.manage('enable',answer['approval'])
        gateway.resume(root)
        require(len(enabled)==2,'missed resume')
        answer['approval']='b'*64
        gateway.resume(root)
        answer['approval']='a'*64
        gateway.resume(root)
        require(len(enabled)==2,'restored consent')
        gateway.manage('enable',answer['approval'])
        gateway.manage('disable')
        gateway.resume(root)
        require(len(enabled)==3,'disable')
        answer['managed']=False
        gateway.manage('enable',answer['approval'])
        gateway.resume(root)
        require(len(enabled)==4,'unexpected unmanaged resume')
    print('PASS new TLS chain for existing key, same hostname, managed restart and opt-out logic')


if __name__=='__main__':
    os.umask(0o077)
    with TemporaryDirectory() as temp:
        exercise(Path(temp))
