"""Run the actual observer in a fresh directory. Trusted outer digest required.
The TLS range source is local, temporary and serves only the pinned public archive.
"""
from argparse import ArgumentParser
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
from zipfile import ZipFile

HISTORY = "TEST-Y-H15.zip"
PIN = "c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d"
RECEIPT = "352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0"
UNIT = 262144


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(blob):
    return sha256(blob).hexdigest()


def interrupt(work, data, node, env, dest):
    paused, finish = Event(), Event()
    ranges = []

    class Ranges(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            match = re.fullmatch(r"bytes=(\d+)-(\d+)", self.headers.get("Range", ""))
            if self.path != "/fixture" or not match:
                self.send_error(400)
                return
            start, last = map(int, match.groups())
            ranges.append([start, last])
            if start == 3 * UNIT:
                paused.set()
                finish.wait(30)
                self.close_connection = True
                return
            payload = data[start:last+1]
            self.send_response(206)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Content-Range", f"bytes {start}-{last}/{len(data)}")
            self.end_headers()
            self.wfile.write(payload)

    # Disposable server identity for 127.0.0.1. No external host, account or client credentials.
    key, cert = work/"local-key", work/"local-cert"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
                    "-days", "1", "-nodes", "-subj", "/CN=localhost", "-addext", "subjectAltName=IP:127.0.0.1",
                    "-keyout", key, "-out", cert], check=True, capture_output=True)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_3
    tls.load_cert_chain(cert, key)
    key.unlink()
    with ThreadingHTTPServer(("127.0.0.1", 0), Ranges) as server:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        loop = Thread(target=server.serve_forever, daemon=True)
        loop.start()
        try:
            url = f"https://127.0.0.1:{server.server_port}/fixture"
            with subprocess.Popen([*node, "--replicate", dest, url], cwd=work, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=dict(env, NODE_EXTRA_CA_CERTS=str(cert))) as proc:
                try:
                    reached = paused.wait(20)
                finally:
                    if proc.poll() is None:
                        proc.kill()
                    out, _ = proc.communicate(timeout=20)
                require(reached and proc.returncode < 0 and not out, "kill at fourth TLS request")
        finally:
            finish.set()
            server.shutdown()
            loop.join()
    cert.unlink()
    require(ranges == [[i*UNIT, (i+1)*UNIT-1] for i in range(4)], "TLS byte ranges")
    require(not (dest/HISTORY).exists() and len(list(dest.glob("*.part"))) == 3, "partial publication")


def run(work, archive, pin):
    raw = archive.read_bytes()
    require(digest(raw) == pin, "outer pin")
    with ZipFile(BytesIO(raw)) as kit:
        manifest = kit.read("SHA256SUMS").decode().splitlines()
        items = {line.split("  ", 1)[1]: line[:64] for line in manifest}
        names = {"observer.cjs", HISTORY, "START.md", "sbom.json", "Containerfile", "proof-notices.txt"}
        require(set(items) == names and len(manifest) == len(items) and
                sorted(kit.namelist()) == sorted(names | {"SHA256SUMS"}), "inventory")
        for name, sha in items.items():
            payload = kit.read(name)
            require(digest(payload) == sha, name)
            (work/name).write_bytes(payload)
    original = work/HISTORY
    data = original.read_bytes()
    require(digest(data) == PIN, "independent public archive")
    node = ["node", work/"observer.cjs"]
    env = dict(PATH=os.environ["PATH"], HOME=str(work))
    calls = []

    def invoke(*args, code=0, status="VERIFIED_PREFIX"):
        proc = subprocess.run([*node, *args], cwd=work, env=env, capture_output=True, timeout=90)
        value = json.loads(proc.stdout)
        require(proc.returncode == code and value["status"] == status and
                value["permissions"] == [] and value["freshness"] == "UNKNOWN", status)
        if code == 2:
            require("receipts" not in value and not proc.stderr, "refusal output")
        else:
            require(value["archive_sha256"] == PIN and value["height"] == 15 and
                    value["execution"] == "NOT_REPLAYED" and value["signatures"] == 180,
                    "historical scope")
        calls.append([status, code])
        return value

    def refused(*args):
        invoke(*args, code=2, status="REJECTED")

    baseline = invoke()
    require([r["height"] for r in baseline["receipts"]] == [2, 3, 13, 14, 15], "transfer heights")
    match = invoke("--receipt", RECEIPT, status="TRANSFER_IN_PREFIX")
    require(match["receipts"] == [baseline["receipts"][2]] and match["receipts"][0]["id"] == RECEIPT
            and (match["receipts"][0]["amount"], match["receipts"][0]["fee"]) == (250, 9), "H13")
    unknown = invoke("--receipt", "0"*64, code=4, status="UNRESOLVED")
    require(unknown["receipts"] == [], "unknown receipt")
    refused("--receipt", "wrong")
    short = work/"short.zip"
    short.write_bytes(data[:-1])
    refused(short)
    replica = work/"private"
    interrupt(work, data, node, env, replica)
    # Invalidate one partial segment and recover from complementary incomplete sources.
    prefix = next(replica.glob("*.part"))
    prefix.write_bytes(bytes(UNIT))
    first, second = work/"a.zip", work/"b.zip"
    first.write_bytes(bytes(5*UNIT) + data[5*UNIT:])
    second.write_bytes(data[:5*UNIT] + bytes(len(data)-5*UNIT))
    original.unlink()
    resumed = invoke("--replicate", replica, first, second)
    transport = resumed.pop("transport")
    require(resumed == baseline and transport["reused_parts"] == 2 and transport["refused"] > 0
            and transport["accepted_bytes"] == len(data)-2*UNIT and not transport["reopened"], "resume")
    first.unlink()
    second.unlink()
    final = replica/HISTORY
    require(final.read_bytes() == data and not (replica.stat().st_mode & 0o077)
            and not (final.stat().st_mode & 0o077), "private restored bytes")
    reopened = invoke("--replicate", replica, "--receipt", RECEIPT, status="TRANSFER_IN_PREFIX")
    require(reopened.pop("transport") == dict(reopened=True, accepted_bytes=0)
            and reopened == match, "cold receipt")
    final.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    refused("--replicate", replica)
    final.unlink()
    rebuilt = invoke("--replicate", replica)
    reuse = rebuilt.pop("transport")
    require(rebuilt == baseline and reuse["accepted_bytes"] == 0 and reuse["reused_parts"] == 10,
            "reconstruct without origin")
    return dict(package_sha256=pin, observer_sha256=items["observer.cjs"], history_sha256=PIN,
                test_sha256=digest(Path(__file__).read_bytes()), node=subprocess.check_output(
                    ["node", "--version"], text=True, env=env).strip(), exit_results=calls,
                replayed_signatures=baseline["signatures"], transfer_count=len(baseline["receipts"]),
                local_tls_interruption_after_parts=3, invalidated_cached_parts=1, complementary_sources=2,
                resume=transport, all_sources_removed_rebuild=reuse, original_h13_reopened=True,
                live=False, private_signer_used=False, independent_hosts=False)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp).resolve(), args.archive.resolve(), args.sha256), indent=2, sort_keys=True))
