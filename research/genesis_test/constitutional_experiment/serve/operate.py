"""Private, on-demand native TEST payments. No automatic owner signing or public exposure."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html import escape
import os
from pathlib import Path
import re
import ssl
import threading

from cryptogenesis.codec import canonical, loads, MAX_BYTES
from . import continuity, node, peer, profile, program
from .custody import publish, require


def provision(seat, wrapping, owner):
    """Explicit one-time permission for an empty seat, local to this TEST project."""
    require(seat in profile.NODES and not any(wrapping.iterdir()), "refuse existing wrapping store")
    publish(wrapping / "admit-once", canonical([profile.build_pin(), seat, owner]))


def startup_gate(seat, data, wrapping, exchange, owner):
    marker = wrapping / "admit-once"
    if not marker.exists():
        require((data / "vault").is_file() and (wrapping / "key").is_file() and
                (data / "genesis.json").is_file() and (data / "chain").is_file() and
                (exchange / "genesis.json").is_file(), "restore the enrolled seat before restart")
        return
    require(not any(data.iterdir()) and not any(exchange.iterdir()) and
            set(wrapping.iterdir()) == {marker} and not marker.is_symlink() and
            marker.read_bytes() == canonical([profile.build_pin(), seat, owner]),
            "refuse re-enrollment or mismatched TEST identity")
    marker.unlink()
    fd = os.open(wrapping, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Payments:
    """Only records that have both finality and a witness quorum are served."""

    def __init__(self, ledger, signer, directory):
        self.signer = signer
        self.ledger = ledger
        self.directory = directory
        self.receipts = {}
        self.guard = threading.Lock()
        self.writer = threading.Lock()
        self.stalled = False
        self.origin = profile.sha(canonical(ledger.genesis))
        # Complete any exact, recorded proposal before accepting new requests.
        while (directory / f"proposal-{self.ledger.height + 1}").is_file():
            body = node.read(directory / f"proposal-{self.ledger.height + 1}")
            item, = body["transactions"]
            self.advance(item)
        for parent in (directory, signer.path):
            for record in parent.iterdir():
                match = re.fullmatch(r"(?:proposal|block|witness|intent|proof)-([0-9]+)(?:-.+)?", record.name)
                require(not match or int(match[1]) <= self.ledger.height,
                        "missing recorded proposal, restore the original evidence")
        print("Private TEST reader ready", self.origin, self.ledger.height, flush=True)

    def advance(self, item):
        next_ledger = self.ledger.fork(reuse_proposal=False)
        continuity.check_payment(next_ledger, item)
        node.take_step(next_ledger, self.signer, self.directory, item)
        require(program._supply(next_ledger) == 10**18, "unexpected supply change")
        txid = continuity.payment_id(item)
        receipt = {"id": txid, "height": next_ledger.height, "block": next_ledger.tip}
        with self.guard:
            require(txid not in self.receipts, "duplicate payment")
            self.receipts[txid] = receipt
            self.ledger = next_ledger
        return receipt

    def submit(self, item):
        txid = continuity.payment_id(item)
        if not self.writer.acquire(blocking=False):
            return 409, {"state": "reconcile"}
        try:
            if txid in self.receipts:
                return 200, self.receipts[txid]
            if self.stalled:
                return 503, {"state": "reconcile"}
            try:
                continuity.check_payment(self.ledger, item)
            except (ValueError, KeyError, TypeError):
                return 422, {"state": "refused"}
            # Once publication starts, any exception leaves admission stopped
            # until durable restart and reconciliation of the same proposal.
            self.stalled = True
            result = self.advance(item)
            self.stalled = False
            return 201, result
        finally:
            self.writer.release()

    def lookup(self, path):
        with self.guard:
            head = node.checkpoint(self.ledger)
            if path == "/head.json":
                return head
            if path == "/genesis.json":
                return self.ledger.genesis
            receipt = re.fullmatch("/receipt/([0-9a-f]{64})", path)
            if receipt:
                return self.receipts.get(receipt[1])
            row = re.fullmatch("/(block|witness)-([1-9][0-9]{0,18})", path)
            if row and int(row[2]) <= head["height"]:
                return node.read(self.signer.path / path[1:])
            if path in ("/", "/en", "/fr"):
                return self.index(path == "/fr", head)
            return None

    def index(self, fr, head):
        lang = "fr" if fr else "en"
        title, note, label, count, last, history = (
            ("Essai privé", "Unités sans valeur. Ouverture publique suspendue.",
             "Bloc certifié et attesté", "Paiements du portefeuille", "Dernier reçu", "Vérifier la chaîne")
            if fr else ("Private TEST", "Valueless units. Public opening on hold.",
             "Certified and witnessed block", "Wallet payments", "Last receipt", "Check the chain"))
        txid = next(reversed(self.receipts), None)
        link = f'<p>{last}<br><a href="/receipt/{txid}">{txid}</a></p>' if txid else ""
        return f"""<!doctype html><html lang="{lang}"><meta charset="utf-8"><title>SOVEREIGN Ω · {title}</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><style>
body{{background:#0d1023;color:#f6f6ff;font:17px/1.6 system-ui;max-width:44rem;margin:6vh auto;padding:1rem;overflow-wrap:anywhere}}
b{{color:#e7c479}} a{{color:#aeeeff}} h1{{font-size:2rem}}nav{{float:right}}</style>
<nav><a href="/en">English</a> · <a href="/fr">Français</a></nav>
<main>SOVEREIGN Ω · v8.8.8<h1>{title}</h1><b>{note}</b>
<p>{escape(self.ledger.genesis['name'])}</p><p>{label} · {head['height']}<br>{count} · {len(self.receipts)}</p>
{link}<p>Genesis SHA-256<br><a href="/genesis.json">{self.origin}</a></p>
<a href="/head.json">{history}</a> · <a href="/block-{head['height']}">{"Bloc" if fr else "Block"}</a> ·
<a href="/witness-{head['height']}">{"Témoins" if fr else "Witnesses"}</a></main></html>""".encode()


def server(payments, config, bind):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, obj):
            html = type(obj) is bytes
            data = obj if html else canonical(obj)
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            obj = payments.lookup(self.path)
            self.respond(200, obj) if obj is not None else self.respond(404, {"state": "unknown"})

        def do_POST(self):
            if self.path != "/submit":
                self.respond(404, {"state": "unknown"})
                return
            try:
                sizes = self.headers.get_all("Content-Length") or []
                require(len(sizes) == 1 and not self.headers.get_all("Transfer-Encoding"), "length")
                length = int(sizes[0])
                require(0 < length <= MAX_BYTES, "size")
                raw = self.rfile.read(length)
                item = loads(raw)
                require(len(raw) == length and raw == canonical(item), "canonical payment")
            except (ValueError, TypeError, RecursionError):
                self.respond(400, {"state": "malformed"})
                return
            result = payments.submit(item)
            try:
                self.respond(*result)
            except (BrokenPipeError, ConnectionResetError, ssl.SSLEOFError):
                # A lost acknowledgement does not roll back certified history.
                return

        def log_message(self, *args):
            pass

    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_3
    tls.load_cert_chain(config / "server.crt", config / "server.key")
    class PrivateReader(ThreadingHTTPServer):
        def get_request(self):
            stream, addr = super().get_request()
            stream.settimeout(10)
            return stream, addr

        def finish_request(self, stream, address):
            with tls.wrap_socket(stream, server_side=True) as connection:
                self.RequestHandlerClass(connection, address, self)
    return PrivateReader(bind, Handler)


def run(seat, data, wrapping, exchange, config, *, hosts=None, port=8443):
    os.umask(0o077)
    roots = [p.resolve(strict=True) for p in (data, wrapping, exchange, config)]
    require(len(set(roots)) == len(roots) and not any(a in b.parents for a in roots for b in roots),
            "distinct storage, wrapping, public and configuration roots required")
    owner = node.read(config / "owner.json")
    startup_gate(seat, data, wrapping, exchange, owner)
    with peer.transport(seat, exchange, hosts) as transport:
        node.fetch = transport
        signer, ledger = node.enroll(seat, data, wrapping, exchange, owner)
        try:
            require(all("visitor" not in row for row in node.read(exchange / "members.json").values()),
                    "external wallet custody required")
            if seat == "node1":
                node.drive(ledger, signer, exchange)
                payments = Payments(ledger, signer, exchange)
                bind = "node1" if hosts is None else "127.0.0.1"
                with server(payments, config, (bind, port)) as svc:
                    svc.serve_forever()
            else:
                while True:
                    node.take_step(ledger, signer, exchange)
        finally:
            signer.close()


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--seat", choices=profile.NODES, required=True)
    for name, default in (("data", "/var/lib/sovereign"), ("wrapping", "/var/lib/wrapping"),
                          ("exchange", "/exchange"), ("config", "/config")):
        args.add_argument("--" + name, type=Path, default=Path(default))
    run(**vars(args.parse_args()))
