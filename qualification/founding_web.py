"""Serve the keyless, protected Genesis Control experience on its enrolled host."""

from argparse import ArgumentParser
from importlib.resources import files
import json
from pathlib import Path
from subprocess import SubprocessError
from tempfile import TemporaryDirectory
from webbrowser import open as open_browser

from cryptogenesis import codec
from cryptogenesis.ledger import _object
from cryptogenesis.wallet_app import WalletHandler, WalletServer
from cryptogenesis.wallet_storage import private_directory, private_lock

from . import founding_session as session


ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/genesis.css": ("control.css", "text/css; charset=utf-8"),
    "/genesis.js": ("control.js", "text/javascript; charset=utf-8"),
    "/dawn.webp": ("dawn.webp", "image/webp"),
}


class GenesisApplication:
    def __init__(self, ceremony):
        self.ceremony = ceremony
        self.routes = {"state": self.state, "receipt": self.receipt, "refresh": self.refresh}

    def state(self, request):
        _object(request, set(), "state request")
        return self.ceremony.state()

    def receipt(self, request):
        _object(request, {"step", "evidence"}, "protected decision submission")
        if type(request["evidence"]) is not str:
            raise ValueError("submit the exact signed JSON receipt")
        return self.ceremony.submit(request["step"], codec.loads(request["evidence"]))

    def refresh(self, request):
        _object(request, set(), "publication readback request")
        try:
            return self.ceremony.refresh_publication()
        except (RuntimeError, OSError, SubprocessError) as error:
            raise ValueError("The authenticated release or witness readback is unavailable.") from error


class GenesisHandler(WalletHandler):
    def _json(self, code, record):
        # This is display JSON. Signed messages remain in the bounded native codec.
        encoded = json.dumps(record, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        self._send(code, encoded.encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        if not self._trusted():
            return self._json(403, {"error": "local Genesis Control origin required"})
        asset = ASSETS.get(self.path)
        if asset is None:
            return self._json(404, {"error": "Genesis Control route not found"})
        name, kind = asset
        self._send(200, files("qualification").joinpath("genesis_web", name).read_bytes(), kind)


class GenesisServer(WalletServer):
    def __init__(self, ceremony, port=0):
        super().__init__(GenesisApplication(ceremony), port)
        self.RequestHandlerClass = GenesisHandler


def launch(workspace, pins_path, *, port, open_window):
    workspace = private_directory(workspace, "the enrolled Genesis workspace must be private", create=False)
    pins = session.enrollment(pins_path)
    with private_lock(workspace / "control.lock"), TemporaryDirectory(dir=workspace) as temporary:
        stage = Path(temporary) / "stage"
        run = session.fetch_stage(pins, stage)
        ceremony = session.FoundingSession(workspace, pins, stage, run)
        with GenesisServer(ceremony, port) as server:
            url = server.origin + "/#" + server.token
            if not open_window or not open_browser(url, new=1):
                print(url, flush=True)
            server.serve_forever()


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True, help="operator-owned private ceremony workspace")
    parser.add_argument("--pins", type=Path, required=True, help="independently retained launch pins")
    parser.add_argument("--port", type=int, default=0, help="private loopback port selected by the operator")
    parser.add_argument("--open", action="store_true", help="open the Founder’s local browser")
    args = parser.parse_args(argv)
    try:
        launch(args.workspace, args.pins, port=args.port, open_window=args.open)
    except KeyboardInterrupt:
        return
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, SubprocessError) as error:
        parser.exit(2, f"Genesis Control is held. {error}\n")


if __name__ == "__main__":
    main()

