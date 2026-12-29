"""Bilingual private HTTPS reader. No signers, writes, registration or live claims."""
import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import ssl

from .readback import verify


def render(report, lang):
    fr = lang == "fr"
    title, notice, label, block, payment, party, supply, records = (
        ("Essai constitutionnel", "Essai isolé terminé. Ouverture publique suspendue.",
         "Réseau", "Bloc final vérifié", "Paiement au visiteur", "Unités reçues",
         "Offre fixe en unités atomiques", "Consulter les reçus vérifiés")
        if fr else
        ("Constitutional TEST", "Isolated experiment completed. Public opening on hold.",
         "Network", "Last verified block", "Visitor payment", "Units received",
         "Fixed supply in atoms", "View verified receipts"))
    details = [(label, report["network"]), (block, report["head"]["height"]),
               (payment, str(report["receipts"][2]["amount"]) + (" atomes TEST" if fr else " TEST atoms")),
               (party, str(report["asset_balances"]["lot"]["recipient"]) + " + 1 NFT"),
               (supply, report["supply_atoms"]), ("Genesis SHA-256", report["genesis_sha256"]),
               ("Point de contrôle SHA-256" if fr else "Checkpoint SHA-256", report["checkpoint_sha256"])]
    rows = "".join(f"<dt>{escape(k)}</dt><dd>{escape(str(v))}</dd>" for k,v in details)
    return f"""<!doctype html><html lang="{lang}"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · SOVEREIGN Ω</title>
<style>body{{background:#101425;color:#f4f4fc;font:17px/1.5 system-ui;margin:6vh auto;
max-width:45rem;padding:1rem}}a{{color:#95e7ff}}h1{{font-size:clamp(1.8rem,6vw,3rem)}}
dt{{color:#c5baff;margin-top:1rem}}dd{{margin:0;overflow-wrap:anywhere}}
strong{{color:#ffe5a5}}nav{{float:right}}</style>
<nav><a href="/en">English</a> · <a href="/fr">Français</a></nav>
<main>SOVEREIGN Ω · v8.8.8<h1>{title}</h1><strong>{notice}</strong>
<dl>{rows}</dl><a href="/receipts.json">{records}</a></main></html>""".encode()


def reader(report, cert, key, port):
    pages = {"/" + lang: render(report, lang) for lang in ("en", "fr")}
    pages["/"] = pages["/en"]
    pages["/receipts.json"] = json.dumps(report, ensure_ascii=True).encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in pages:
                self.send_error(404)
                return
            body = pages[self.path]
            self.send_response(200)
            self.send_header("Content-Type", ("application/json" if self.path.endswith(".json")
                                              else "text/html") + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_3
    tls.load_cert_chain(cert, key)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    return server


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("directory", type=Path)
    a.add_argument("genesis")
    a.add_argument("checkpoint")
    a.add_argument("--cert", required=True)
    a.add_argument("--key", required=True)
    a.add_argument("--port", type=int, default=8443)
    args = a.parse_args()
    history = verify(args.directory, args.genesis, args.checkpoint)
    with reader(history, args.cert, args.key, args.port) as httpd:
        httpd.serve_forever()
