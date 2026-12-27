"""Two local TLS epochs with a private test certificate. The only socket target is loopback."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "browser_visitor_service" / "renewal_review")]
from check_h5_extensions import load
from https_lease import check, verify_context

# Numeric label only, accepted by the production global-address check.
# The temporary, self-signed leaf is trusted only in this process.
LABEL = "192.0.0.9"


def rejected(call):
    try:
        call()
    except (ValueError, ssl.SSLError):
        return
    raise AssertionError("invalid TLS session accepted")


def epoch(directory, old_pin):
    import community_https as edge
    from community_public_relay import VisitorRelay
    from public_visitor_application import CommunityVisitorApplication, FRONT, digest, hexsha
    import community_public_relay as relay
    import community_h5_policy as policy

    cert, key = directory / "leaf.pem", directory / "key.pem"
    subprocess.run(["openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:P-256",
                    "-nodes","-days","5","-subj","/CN=disposable","-addext","subjectAltName=IP:"+LABEL,
                    "-keyout",str(key),"-out",str(cert)],check=True,stderr=subprocess.PIPE,timeout=15)
    pin = sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
    check(pin != old_pin)
    stop = int(time.time()) + 72*3600 + 60
    switch = Event()
    switch.set()
    assets = {k: k.encode() for k in FRONT}
    profile = dict(mode="community-00001-public-h5-v1", origin="https://"+LABEL,
                   room="c"*64, chain="temporary", assets_sha256=digest({k:hexsha(v) for k,v in assets.items()}))
    calls = []
    with patch.object(policy, "CHAIN", digest("temporary")), patch.object(relay, "CHAIN", digest("temporary")):
        gate = VisitorRelay("temporary", verified_head=None, protected=switch.is_set,
                            exchange=lambda *a:calls.append(a), admit_budget=lambda *_:False)
        app = CommunityVisitorApplication(profile=profile, expected_profile_sha256=digest(profile),
              assets=assets, admission=gate, snapshot=lambda:({},{}), enabled=True)
    with patch.dict(os.environ, {"SSL_CERT_FILE":str(cert)}):
        ctx = edge.verified_ipv4_context(cert, key, LABEL, pin)
        expires = verify_context(ctx, LABEL, pin, stop, switch.is_set)
        rejected(lambda: verify_context(ctx, LABEL, pin, expires, switch.is_set))
        rejected(lambda: verify_context(ctx, LABEL, pin, stop, lambda:False))
        rejected(lambda: verify_context(ctx, "192.0.2.10", pin, stop, switch.is_set))
        def serve(listener, head):
            return edge.serve_pinned_ipv4(listener, app, switch.is_set, stop, chain=cert, key=key,
                        expected_origin=app.origin, expected_leaf_sha256=head)
        with socket.create_server(("127.0.0.1", 0)) as refused:
            rejected(lambda: serve(refused, old_pin))
            check(refused.fileno() == -1)
        with socket.create_server(("127.0.0.1", 0)) as listener, ThreadPoolExecutor(1) as pool:
            remote = listener.getsockname()
            check(remote[0] == "127.0.0.1")
            task = pool.submit(serve, listener, pin)
            try:
                origin = ssl.create_default_context(cafile=str(cert))
                origin.set_alpn_protocols(["http/1.1"])
                for target, result in (("/",b"index.html"),("/fr.html",b"fr.html")):
                    with socket.create_connection(remote,timeout=4) as conn:
                        with origin.wrap_socket(conn,server_hostname=LABEL) as sock:
                            check(sock.selected_alpn_protocol()=="http/1.1")
                            check(sha256(sock.getpeercert(binary_form=True)).hexdigest()==pin)
                            sock.sendall(("GET "+target+" HTTP/1.1\r\nHost: "+LABEL+"\r\n\r\n").encode())
                            response = sock.makefile("rb").read()
                            check(response.startswith(b"HTTP/1.1 200") and response.endswith(b"\r\n\r\n"+result))
            finally:
                switch.clear()
                task.result(timeout=6)
            check(listener.fileno() == -1 and calls == [])
    return pin


if __name__ == "__main__":
    os.umask(0o077)
    load(Path(sys.argv[1]).resolve(strict=True))
    previous = "0"*64
    for _ in range(2):
        with TemporaryDirectory() as tmp:
            previous = epoch(Path(tmp), previous)
    print("PASS two isolated TLS starts, changed leaf, four EN/FR marker GETs, wrong SAN, stale pin, "
          "expiry at STOP and protection loss refused. No public issuance or network access.")
