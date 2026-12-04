"""Serve the bundled exact-integer model on the local loopback interface."""

from argparse import ArgumentParser
from functools import partial
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.resources import files
from urllib.parse import urlsplit


ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/workbench.css": ("workbench.css", "text/css; charset=utf-8"),
    "/workbench.mjs": ("workbench.mjs", "text/javascript; charset=utf-8"),
    "/model.mjs": ("model.mjs", "text/javascript; charset=utf-8"),
}
CONTENT_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


def local_assets():
    package = files(__package__)
    assets = {url: (package.joinpath(name).read_bytes(), kind) for url, (name, kind) in ASSETS.items()}
    digest = sha256(assets["/model.mjs"][0]).hexdigest()
    assets["/identity.mjs"] = (f'export const modelSha256 = "{digest}";\n'.encode(), "text/javascript; charset=utf-8")
    return assets


class WorkbenchHandler(BaseHTTPRequestHandler):
    timeout = 5

    def __init__(self, *args, assets, **kwargs):
        self.assets = assets
        super().__init__(*args, **kwargs)

    def do_GET(self):
        self.respond(send_body=True)

    def do_HEAD(self):
        self.respond(send_body=False)

    def respond(self, *, send_body):
        port = self.server.server_port
        if self.headers.get("Host") not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            self.send_error(403)
            return
        asset = self.assets.get(urlsplit(self.path).path)
        if not asset:
            self.send_error(404)
            return
        body, media_type = asset
        self.send_response(200)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", CONTENT_POLICY)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if send_body:
            self.wfile.write(body)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    with HTTPServer(("127.0.0.1", args.port), partial(WorkbenchHandler, assets=local_assets())) as server:
        print(f"SOVEREIGN Ω 100T workbench · http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
