"""Serve funded native procurement orders through enrolled idempotent providers."""

from argparse import ArgumentParser
from base64 import b64encode
from http.server import BaseHTTPRequestHandler, HTTPServer
from ipaddress import ip_address
from pathlib import Path
from ssl import PROTOCOL_TLS_SERVER, SSLContext, create_default_context
from subprocess import DEVNULL, TimeoutExpired, run
from tempfile import TemporaryFile

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError, _identifier, _object
from cryptogenesis.wallet import read_json

from .proof_bundle import load_history
from .service_order import LIMIT, Supplier, _endpoint, https_post


SCHEMA = "sovereign.supplier-provider.v1"


def adapters(routes, *, post=https_post):
    """Call an exact provider route which durably deduplicates the full effect identity."""
    _object(routes, label="enrolled service routes")
    if not routes:
        raise LedgerError("enroll at least one service route")
    enrolled = {}
    for name, entry in routes.items():
        _identifier(name, "service")
        _object(entry, {"url", "ca", "certificate", "key"}, "supplier backend")
        context = create_default_context(cafile=entry["ca"])
        context.load_cert_chain(entry["certificate"], entry["key"])
        enrolled[name] = _endpoint(entry["url"]), context

    def operate(order, service, inputs):
        if service not in enrolled:
            raise LedgerError("the supplier has no enrolled adapter for this service")
        route, context = enrolled[service]
        request = {"schema": SCHEMA, "order": order, "service": service, "input": inputs}
        commitment = digest("sovereign-supplier-provider-request-v1", request)
        reply = post(route, request, order, context=context)
        _object(reply, {"schema", "order", "request", "result"}, "idempotent backend receipt")
        if (reply["schema"], reply["order"], reply["request"]) != (SCHEMA, order, commitment):
            raise LedgerError("provider receipt names another order or request")
        return reply["result"]

    return operate


def signing_command(path):
    if not path.is_absolute() or not path.is_file():
        raise ValueError("enroll the absolute local supplier signer executable")

    def sign(message):
        data = canonical({"schema": "sovereign.supplier-signing.v1",
                          "message": b64encode(message).decode("ascii")})
        with TemporaryFile() as output:
            response = run([str(path)], input=data, stdout=output, stderr=DEVNULL,
                           env={"PATH": "/usr/bin:/bin", "LANG": "C"}, timeout=12, check=False)
            output.seek(0)
            raw = output.read(LIMIT + 1)
        if response.returncode or not 1 <= len(raw) <= LIMIT:
            raise LedgerError("the enrolled supplier signer did not approve this delivery")
        return loads(raw)

    return sign


def handler(current, provider, store, operate, sign):
    class Orders(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def setup(self):
            self.request.settimeout(15)
            super().setup()

        def do_POST(self):
            try:
                size = self.headers.get_all("Content-Length")
                if (self.path != "/orders" or not size or len(size) != 1 or not size[0].isascii() or not size[0].isdecimal()
                        or not 1 <= int(size[0]) <= LIMIT or self.headers.get("Transfer-Encoding")
                        or self.headers.get_content_type() != "application/json"):
                    self.send_error(400)
                    return
                order = loads(self.rfile.read(int(size[0])))
                if self.headers.get_all("Idempotency-Key") != [order["id"].split(":")[0]]:
                    self.send_error(400)
                    return
                with Supplier(store) as journal:
                    result = journal.fulfill(current(), order, provider, operate, sign, ordered_effect=True)
                body = canonical(result)
            except (OSError, ValueError, TypeError, KeyError, AttributeError, TimeoutExpired):
                self.send_error(409)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return Orders


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    for name in ("history", "pins", "store", "routes", "signer", "certificate", "key"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--port", type=int, default=38603)
    parser.add_argument("--listen", default="127.0.0.1")
    parser.add_argument("--check-config", action="store_true")
    args = parser.parse_args(argv)
    if ip_address(args.listen).version != 4 or not ip_address(args.listen).is_loopback or not 1024 <= args.port <= 65535:
        parser.error("bind the supplier to an IPv4 loopback port behind its independently managed HTTPS edge")
    provider = _identifier(args.provider, "enrolled supplier")
    operate, sign = adapters(read_json(args.routes)), signing_command(args.signer)
    context = SSLContext(PROTOCOL_TLS_SERVER)
    context.load_cert_chain(args.certificate, args.key)

    def current():
        return load_history(args.history, read_json(args.pins))

    if provider not in current().state["accounts"]:
        parser.error("the supplier is absent from the certified chain")
    with Supplier(args.store):
        pass
    if args.check_config:
        print('{"configuration":"valid","listener":"held"}')
        return
    with HTTPServer((args.listen, args.port), handler(current, provider, args.store, operate, sign)) as listener:
        listener.socket = context.wrap_socket(listener.socket, server_side=True, do_handshake_on_connect=False)
        listener.serve_forever()


if __name__ == "__main__":
    main()
