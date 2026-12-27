"""Run the valueless Linux recovery wallet on loopback using a dedicated TEST directory."""
import argparse
from hashlib import sha256
from importlib import metadata, util
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
BASE = "cryptogenesis-omega-constitutional-test"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_installation():
    require(sys.platform.startswith("linux"), "This TEST companion requires Linux")
    require(metadata.version(BASE) == "8.8.8rc7", "Install the exact RC7 TEST wheel")
    try:
        metadata.distribution("cryptogenesis-omega")
    except metadata.PackageNotFoundError:
        pass
    else:
        raise ValueError("Use a clean TEST environment without the ordinary distribution")
    root = Path(metadata.distribution(BASE).locate_file("")).resolve()
    require(root == HERE.parent, "The companion and RC7 must share an isolated installation")
    inventory = json.loads((HERE / "runtime.json").read_bytes())
    require(len(inventory) == 989, "Incomplete TEST inventory")
    for package in ("cryptogenesis", "qualification", "sovereign_compute"):
        module = util.find_spec(package)
        require(module and module.submodule_search_locations is not None
                and {Path(x).resolve() for x in module.submodule_search_locations} == {root / package},
                "Unexpected TEST package origin")
        if package == "qualification":
            require(module.origin is None, "Expected a TEST namespace package")
        else:
            require(module.origin and Path(module.origin).resolve() == root / package / "__init__.py",
                    "Unexpected TEST package entry")
    for name, expected in inventory.items():
        item = root / name
        require(item.is_relative_to(root) and item.resolve(strict=True) == item
                and item.is_file() and sha256(item.read_bytes()).hexdigest() == expected,
                "Installed RC7 payload differs from the reviewed wheel")
    return len(inventory)


def serve(directory, launch, export=None):
    from cryptogenesis import wallet
    from cryptogenesis.wallet_app import (ASSETS, CheckpointWalletHistory, WalletHandler,
        WalletServer, desktop_instance, open_wallet_window)
    from cryptogenesis.wallet_network import WalletNetwork
    from cryptogenesis.wallet_sdk import Vault
    from cryptogenesis.wallet_storage import private_directory
    from .portable import MARKER, STATE, PortableWallet, open_directory

    class TestNetwork(WalletNetwork):
        def _check(self, profile, pin, origin):
            require(type(origin) is str and re.fullmatch(r"http://127[.]0[.]0[.]1:[1-9][0-9]{0,4}", origin),
                    "Select a local TEST gateway on 127.0.0.1")
            scope, gateway = super()._check(profile, pin, origin)
            require(scope == "research", "Only valueless TEST profiles are accepted")
            return scope, gateway

    class TestHandler(WalletHandler):
        def do_GET(self):
            if self.path not in ("/", "/wallet.js") or not self._trusted():
                return super().do_GET()
            name, mime = ASSETS[self.path]
            return self._send(200, (HERE / name).read_bytes(), mime)

    root = directory.absolute()
    require(root.resolve() == root, "Select a dedicated TEST directory without symbolic links")
    if export is not None:
        import getpass
        import warnings
        from base64 import b64encode

        name, output = export
        require(not os.path.lexists(root / MARKER), "Use a stopped native TEST wallet")
        require(sys.stdin.isatty(), "Use a private local terminal")
        require(output.is_absolute() and output.resolve() == output and not output.is_relative_to(root)
                and not os.path.lexists(output), "Use a new absolute file outside the wallet")
        private_directory(output.parent, "Use a private destination directory", create=False)
        # Inspect an existing managed, loopback TEST wallet. Do not start a
        # server, sync, sign, send or write a marker inside the source.
        for folder in (root, root / "network", root / "vault", root / "vault/local-state"):
            private_directory(folder, "Expected a private RC7 TEST source directory", create=False)
        with desktop_instance(root / "vault"):
            network = TestNetwork(root / "network", allow_valueless_loopback=True)
            chain = network.describe()["chain_id"]
            require(chain, "Missing local TEST profile")
            # Native RC7 wallets have no companion index. This object only exports,
            # never runs a server or publishes a transaction.
            from cryptogenesis.wallet_outbox import inventory

            class NativeSource(PortableWallet):
                def records(self, chain):
                    require(not os.path.lexists(self.local._network(chain) / STATE),
                            "Portable reservations in a native TEST directory")
                    return inventory(self.local, chain)

            app = NativeSource(CheckpointWalletHistory(network=network), Vault(root / "vault"), network=network)
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                password = getpass.getpass("TEST passphrase / Phrase secrète TEST : ")
            result = app.backup(dict(name=name, password=b64encode(password.encode()).decode(), chain_id=chain))
            wallet.write_json(output, result)
            require(wallet._read_regular(output, private=True) == result, "Export verification failed")
            print("TEST export verified / Exportation TEST vérifiée")
        return
    open_directory(root)
    require(not any(os.path.lexists(root / part) for part in ("network", "vault")),
            "Keep native and portable TEST storage separate")
    vault = Vault(root / "portable-vault")
    with desktop_instance(vault.root):
        network = TestNetwork(root / "portable-network", allow_valueless_loopback=True)
        app = PortableWallet(CheckpointWalletHistory(network=network), vault, network=network)
        with WalletServer(app) as server:
            server.RequestHandlerClass = TestHandler
            url = server.origin + "/#" + server.token
            if launch:
                open_wallet_window(url)
            else:
                print(url, flush=True)
            server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, help="Dedicated private TEST storage")
    parser.add_argument("--launch", action="store_true", help="Open the local TEST wallet")
    parser.add_argument("--check", action="store_true", help="Check the installed payload, then exit")
    parser.add_argument("--export-from", type=Path, help="Stopped native RC7 loopback TEST directory")
    parser.add_argument("--vault", help="Name of the existing TEST vault to export")
    parser.add_argument("--output", type=Path, help="Fresh absolute file in another private folder")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        count = check_installation()
        if args.check:
            print(f"PASS {count} RC7 TEST payload files, loopback only")
            return
        if any(x is not None for x in (args.export_from, args.vault, args.output)):
            if not (args.export_from and args.vault and args.output) or args.launch or args.data_dir:
                parser.error("Use --export-from DIR --vault NAME --output ABSOLUTE_FILE")
            serve(args.export_from, False, (args.vault, args.output))
            return
        if args.data_dir is None:
            parser.error("Choose a dedicated --data-dir for disposable TEST keys")
        serve(args.data_dir, args.launch)
    except (OSError, ValueError, KeyError, TypeError, metadata.PackageNotFoundError) as error:
        parser.exit(2, f"{error}\n")
    except KeyboardInterrupt:
        return
