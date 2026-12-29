"""One-off TEST helpers. Keys never leave their generating container's volumes."""
import sys
import os
import ssl
import http.client
import subprocess
from pathlib import Path

from .custody import publish, require
from . import profile


def tls(owner, server, wallet):
    policy = (owner / "owner.json").read_bytes()
    require(not any(server.iterdir()) and not any(wallet.iterdir()), "refuse config replacement")
    key, cert = server / "server.key", server / "server.crt"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
                    "-noenc", "-days", "1", "-keyout", str(key), "-out", str(cert), "-subj", "/CN=node1",
                    "-addext", "subjectAltName=DNS:node1,IP:127.0.0.1"], check=True, capture_output=True)
    publish(server / "owner.json", policy)
    publish(wallet / "ca.crt", cert.read_bytes())


def pages(host, port, ca, genesis):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_verify_locations(cafile=str(ca))
    for lang in ("en", "fr"):
        conn = http.client.HTTPSConnection(host, port, context=ctx, timeout=10)
        try:
            conn.request("GET", "/" + lang)
            answer = conn.getresponse()
            raw = answer.read()
            require(answer.status == 200 and genesis.encode() in raw and
                    f'lang="{lang}"'.encode() in raw, "different served language or origin")
        finally:
            conn.close()


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1] == "tls":
        tls(*(Path(x) for x in sys.argv[2:]))
    elif sys.argv[1] == "provision":
        from . import operate, node
        operate.provision(sys.argv[2], Path("/var/lib/wrapping"), node.read(Path("/config/owner.json")))
    elif sys.argv[1] == "pages":
        pages("node1", 8443, "/config/ca.crt", sys.argv[2])
    else:
        raise SystemExit("unknown fixture task")
