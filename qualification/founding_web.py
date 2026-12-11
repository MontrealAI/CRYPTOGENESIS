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

from . import founding_bootstrap, founding_session as session
from .repository_release_identity import LEGACY_IDENTITY, RepositoryReleaseIdentity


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
        if isinstance(ceremony, founding_bootstrap.FoundingBootstrap):
            self.routes["initiate"] = self.initiate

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
        return self.ceremony.refresh_publication()

    def initiate(self, request):
        _object(request, set(), "ceremony initiation")
        return self.ceremony.begin()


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


def launch(workspace, pins_path, *, port, open_window, source=None, tree=None, publication_pin=None,
           repository_release=None, release_identity=LEGACY_IDENTITY):
    workspace = private_directory(workspace, "the Genesis workspace must be private", create=pins_path is None)
    with private_lock(workspace / "control.lock"), TemporaryDirectory(dir=workspace) as temporary:
        if pins_path is None:
            ceremony = founding_bootstrap.FoundingBootstrap(workspace, source, tree, Path(temporary),
                                                           publication_pin=publication_pin,
                                                           repository_release=repository_release,
                                                           release_identity=release_identity)
        else:
            pins = session.enrollment(pins_path)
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
    parser.add_argument("--pins", type=Path, help="independently retained launch pins for a previously assembled package")
    parser.add_argument("--source", help="exact reviewed engine source for a new ceremony")
    parser.add_argument("--tree", help="exact reviewed engine Git tree for a new ceremony")
    parser.add_argument("--publication-pin", help="independently trusted software publication policy commitment")
    parser.add_argument("--release-tag", help="independently retained immutable repository release tag")
    parser.add_argument("--repository-release-id", type=int, help="independently retained immutable GitHub release ID")
    parser.add_argument("--repository-manifest-sha256", help="independently retained repository software manifest digest")
    parser.add_argument("--port", type=int, default=0, help="private loopback port selected by the operator")
    parser.add_argument("--open", action="store_true", help="open the Founder’s local browser")
    args = parser.parse_args(argv)
    if args.pins is None and not (args.source and args.tree):
        parser.error("a new ceremony requires the enrolled --source and --tree")
    repository_release = (args.repository_release_id, args.repository_manifest_sha256)
    if (args.release_tag is not None or any(value is not None for value in repository_release)) and (
        not all(repository_release) or not args.publication_pin or args.pins is not None
    ):
        parser.error("repository software requires the exact release ID, manifest digest and independent policy pin")
    if args.pins is not None and (args.source or args.tree or args.publication_pin):
        parser.error("select either an existing --pins package or a new --source and --tree ceremony")
    try:
        identity = LEGACY_IDENTITY if args.release_tag is None else RepositoryReleaseIdentity(args.release_tag)
        launch(args.workspace, args.pins, port=args.port, open_window=args.open, source=args.source, tree=args.tree,
               publication_pin=args.publication_pin,
               repository_release=repository_release if args.repository_release_id is not None else None,
               release_identity=identity)
    except KeyboardInterrupt:
        return
    except (ValueError, OSError, KeyError, TypeError, RuntimeError, SubprocessError) as error:
        parser.exit(2, f"Genesis Control is held. {error}\n")


if __name__ == "__main__":
    main()

