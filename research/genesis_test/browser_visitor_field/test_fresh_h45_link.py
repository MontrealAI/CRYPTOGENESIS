"""Local disposable transport identities only. No listener, cloud or vault."""
import unittest,subprocess,tempfile,ssl,socket,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from fresh_h45_link import owner_connect,receive_owner,fingerprint,Window,binding


def fixture(root,name,purpose,ip):
    files=[root/(name+suffix) for suffix in (".key",".crt",".der")]
    opts=["-addext","subjectAltName=IP:"+ip] if purpose=="serverAuth" else []
    subprocess.run(["/usr/bin/openssl","req","-x509","-newkey","ec","-pkeyopt",
        "ec_paramgen_curve:P-256","-nodes","-days","1","-subj","/CN=H45-"+name,
        "-addext","basicConstraints=critical,CA:FALSE","-addext","keyUsage=critical,digitalSignature",
        "-addext","extendedKeyUsage="+purpose,*opts,"-keyout",files[0],"-out",files[1]],
        check=True,capture_output=True)
    der=ssl.PEM_cert_to_DER_cert(files[1].read_text())
    files[2].write_bytes(der)
    for file in files:
        file.chmod(0o600)
    return fingerprint(der)


class SocketTest(unittest.TestCase):
    def test_pair(self):
        ip="9.9.9.9"
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            client=fixture(p,"local","clientAuth",ip)
            server=fixture(p,"server","serverAuth",ip)
            args=("a"*64,client,server,Window(int(time.time())+12,lambda:True))
            original=ssl.create_default_context
            def trusted(purpose):
                return original(purpose,cafile=str(p/"server.crt"))
            pairs=[socket.socketpair() for _ in range(2)]
            for pair in pairs:
                for s in pair:self.addCleanup(s.close)
            class Listener:
                def getsockname(self):return (ip,443)
                def settimeout(self,n):pass
                def accept(self):return remote.pop(0),(ip,33333)
            remote,local=map(list,zip(*pairs))
            with patch("ssl.create_default_context",trusted),patch("socket.create_connection",side_effect=local):
                with ThreadPoolExecutor(1) as executor:
                    worker=executor.submit(receive_owner,Listener(),ip,p/"server.crt",p/"server.key",*args)
                    owner=owner_connect(p,ip,*args)
                    self.addCleanup(owner.close)
                    service=worker.result()
                    self.addCleanup(service.close)
                    service.write(b"challenge")
                    self.assertEqual(owner.read(),b"challenge")
                    owner.write(b"verified")
                    self.assertEqual(service.read(),b"verified")
                    args[-1].confirm=lambda:False
                    self.assertRaises(ValueError,owner.write,b"after-stop")
            self.assertRaises(ValueError,binding,args[0],client,client,args[-1].stop)

class OwnerKeepalive(unittest.TestCase):
    def test_real_tcp_both_directions(self):
        from fresh_h45_link import keep_owner_route
        with socket.socket() as server:
            server.bind(('127.0.0.1', 0))
            server.listen(1)
            with socket.create_connection(server.getsockname()) as client:
                peer, _ = server.accept()
                with peer:
                    for endpoint in (peer, client):
                        keep_owner_route(endpoint)
                        self.assertEqual(endpoint.getsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE), 1)
                        self.assertEqual(endpoint.getsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE), 30)
                        self.assertEqual(endpoint.getsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL), 15)
                    client.sendall(b'one')
                    self.assertEqual(peer.recv(3), b'one')
