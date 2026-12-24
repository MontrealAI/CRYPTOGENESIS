"""Loopback transport only. No provider, signing or chain writes."""
import socket, ssl, subprocess, tempfile, threading, time
from unittest.mock import patch
from community_https import serve, context
from community_public_relay import VisitorRelay
from public_visitor_application import CommunityVisitorApplication, digest, FRONT


def test_https():
    on = threading.Event()
    on.set()
    assets = {k:k.encode() for k in FRONT}
    profile = dict(mode="community-00001-public-h5-v1",origin="https://example.org",
                   room="f"*64,chain="fixture",assets_sha256=digest({
                       k:__import__("hashlib").sha256(v).hexdigest() for k,v in assets.items()}))
    calls=[]
    with patch("community_h5_policy.CHAIN",digest("fixture")), patch("community_public_relay.CHAIN",digest("fixture")):
        relay=VisitorRelay("fixture",verified_head=None,protected=on.is_set,
                           exchange=lambda *args:calls.append(args),admit_budget=lambda *_:True)
        app=CommunityVisitorApplication(profile=profile,expected_profile_sha256=digest(profile),
            assets=assets,admission=relay,snapshot=lambda:({},{}),enabled=True)
    with tempfile.TemporaryDirectory() as tmp:
        cert,key=tmp+"/cert",tmp+"/key"
        subprocess.run(["openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:P-256",
                        "-nodes","-days","1","-subj","/CN=localhost","-addext","subjectAltName=DNS:localhost",
                        "-out",cert,"-keyout",key],check=True,stderr=subprocess.DEVNULL)
        client=ssl.create_default_context(cafile=cert)
        listener=socket.create_server(("127.0.0.1",0))
        addr=listener.getsockname()
        server=threading.Thread(target=serve,args=(listener,context(cert,key),app,on.is_set,int(time.time())+60))
        server.start()
        def send(msg):
            with client.wrap_socket(socket.create_connection(addr,timeout=3),server_hostname="localhost") as s:
                s.sendall((msg+"\r\n\r\n").encode())
                return s.makefile("rb").read()
        try:
            base="GET / HTTP/1.1\r\nHost: example.org"
            assert send(base).endswith(b"\r\n\r\nindex.html")
            assert send(base.replace("/ ","/fr.html ")).endswith(b"\r\n\r\nfr.html")
            assert send(base.replace("example.org","other.org")).startswith(b"HTTP/1.1 404")
            for extra in ["Host: example.org","Transfer-Encoding: chunked","Content-Length: 131073"]:
                assert send(base+"\r\n"+extra).startswith(b"HTTP/1.1 400")
            assert send(base.replace("/ ","/admin ")).startswith(b"HTTP/1.1 404")
            assert not calls
        finally:
            on.clear()
            server.join(3)
        assert not server.is_alive() and listener.fileno()==-1


if __name__=="__main__":
    test_https()
