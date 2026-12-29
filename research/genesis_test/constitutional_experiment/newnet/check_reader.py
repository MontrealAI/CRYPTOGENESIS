"""Detached replay with local private TLS trust only. No public TLS authority."""
from http.client import HTTPSConnection
import json
from pathlib import Path
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from .gateway import reader
from .readback import verify
from .custody import require


def check(directory, genesis, checkpoint):
    report = verify(Path(directory), genesis, checkpoint)
    with TemporaryDirectory() as temp:
        key, cert = Path(temp) / "key.pem", Path(temp) / "cert.pem"
        subprocess.run(["openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:prime256v1",
                        "-noenc","-days","1","-keyout",str(key),"-out",str(cert),
                        "-subj","/CN=localhost","-addext","subjectAltName=IP:127.0.0.1"],
                       check=True, capture_output=True)
        with reader(report, cert, key, 0) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                ctx = ssl.create_default_context(cafile=str(cert))
                for path in ("/en", "/fr", "/receipts.json"):
                    conn = HTTPSConnection(*server.server_address, context=ctx, timeout=10)
                    conn.request("GET", path)
                    r = conn.getresponse()
                    content = r.read()
                    require(r.status == 200, "HTTPS reader unavailable")
                    if path == "/receipts.json":
                        require(json.loads(content) == report, "receipt readback differs")
                    else:
                        require(f'lang="{path[1:]}"'.encode() in content and genesis.encode() in content
                                and checkpoint.encode() in content, "language or pins differ")
                    conn.close()
            finally:
                server.shutdown()
                thread.join()
    return report


if __name__ == "__main__":
    print(json.dumps(check(*sys.argv[1:]), indent=2))
