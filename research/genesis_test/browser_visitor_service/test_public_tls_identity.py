"""Offline test with temporary self-signed fixtures. No listening sockets."""
import hashlib
import ssl
import subprocess
import tempfile
from pathlib import Path
from community_https import context, _verify_pair

with tempfile.TemporaryDirectory() as work:
    p = Path(work)
    cert, key = p/'leaf.pem', p/'key.pem'
    subprocess.run(['openssl','req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1',
                    '-nodes','-days','1','-subj','/CN=fixture','-addext','subjectAltName=IP:192.0.2.10',
                    '-keyout',key,'-out',cert], check=True)
    digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
    server = context(cert,key)
    def verify(ip, pin, trusted=True):
        client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        if trusted:
            client.load_verify_locations(cafile=str(cert))
        client.set_alpn_protocols(['http/1.1'])
        _verify_pair(server,client,ip,pin)
    verify('192.0.2.10',digest)
    for ip,pin,trust,error in [
        ('192.0.2.11',digest,True,ssl.SSLCertVerificationError),
        ('192.0.2.10',digest,False,ssl.SSLCertVerificationError),
        ('192.0.2.10','0'*64,True,ValueError)]:
        try:
            verify(ip,pin,trust)
        except error:
            continue
        raise AssertionError('invalid TLS identity accepted')
    print('PASS matching IP, mismatched IP, untrusted chain, different leaf')
