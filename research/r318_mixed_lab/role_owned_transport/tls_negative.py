"""Actual TLS rejection of untrusted client and wrong server trust; no role traffic."""
import tempfile, ssl, socket, json
from pathlib import Path
from tls_carrier import TLSChannel,pair,context,write_frame,read_frame
from cryptogenesis import codec
def main():
    with tempfile.TemporaryDirectory() as x:
        root=Path(x);root.chmod(0o700)
        ch=TLSChannel('v1',root/'v1','0'*64)
        try:
            good=ch.call('policy')
            other_cert,other_key=pair(root,'other')
            a=context(False,other_cert,other_key,ch.server_cert)
            rejected=False
            try:
                with socket.create_connection(('127.0.0.1',ch.port),timeout=20) as c:
                    with a.wrap_socket(c,server_hostname='localhost') as t:
                        write_frame(t,codec.canonical({'op':'policy'}));read_frame(t)
            except (ssl.SSLError,ConnectionError,ValueError,OSError):rejected=True
            assert rejected,'INVALID_CLIENT_ADMITTED'
            b=context(False,ch.client_cert,ch.client_key,other_cert)
            rejected=False
            try:
                with socket.create_connection(('127.0.0.1',ch.port),timeout=20) as c:
                    with b.wrap_socket(c,server_hostname='localhost') as t:pass
            except (ssl.SSLError,ConnectionError,ValueError,OSError):rejected=True
            assert rejected,'INVALID_SERVER_ADMITTED'
            assert ch.call('policy')==good
            print(json.dumps({'untrusted_client_refused':True,'wrong_server_trust_refused':True,'original_policy_retained':True,'scope':'loopback TLS1.3 genuine sockets, no independent administration'}))
        finally:ch.stop()
if __name__=='__main__':main()
