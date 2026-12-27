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
PREVIOUS = {"profile": "rc5-loopback-recovery-v1", "live": False}
MARK = {"profile": "rc5-loopback-recovery-v2", "live": False}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_installation():
    require(sys.platform.startswith("linux"), "This TEST companion requires Linux")
    require(metadata.version(BASE) == "8.8.8rc5", "Install the exact RC5 TEST wheel")
    try:
        metadata.distribution("cryptogenesis-omega")
    except metadata.PackageNotFoundError:
        pass
    else:
        raise ValueError("Use a clean TEST environment without the ordinary distribution")
    root = Path(metadata.distribution(BASE).locate_file("")).resolve()
    require(root == HERE.parent, "The companion and RC5 must share an isolated installation")
    inventory = json.loads((HERE / "runtime.json").read_bytes())
    require(len(inventory) == 988, "Incomplete TEST inventory")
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
                "Installed RC5 payload differs from the reviewed wheel")
    return len(inventory)


def serve(directory, launch):
    from cryptogenesis import wallet
    from cryptogenesis.wallet_app import (ASSETS, CheckpointWalletHistory, WalletHandler,
        WalletServer, desktop_instance, open_wallet_window)
    from cryptogenesis.wallet_network import WalletNetwork
    from cryptogenesis.wallet_sdk import Vault
    from cryptogenesis.wallet_storage import private_directory
    from .portable import PortableWallet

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
    private_directory(root, "Use a private TEST directory")
    marker = root / "rc5-recovery-test.json"
    if not any(root.iterdir()):
        wallet.write_json(marker, MARK)
    require(marker.is_file() and not marker.is_symlink() and wallet._read_regular(marker, private=True) in (PREVIOUS, MARK),
            "Use an empty directory or this companion's own TEST directory")
    vault = Vault(root / "vault")
    with desktop_instance(vault.root):
        # The prior TEST companion cannot see restored reservations. Keep it
        # from reopening a directory used by the portable build.
        current = wallet._read_regular(marker, private=True)
        require(current in (PREVIOUS, MARK), "Unexpected TEST directory")
        if current == PREVIOUS:
            wallet.write_json(marker, MARK, replace=True)
            require(wallet._read_regular(marker, private=True) == MARK, "TEST upgrade incomplete")
        network = TestNetwork(root / "network", allow_valueless_loopback=True)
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
    args = parser.parse_args()
    os.umask(0o077)
    try:
        count = check_installation()
        if args.check:
            print(f"PASS {count} RC5 TEST payload files, loopback only")
            return
        if args.data_dir is None:
            parser.error("Choose a dedicated --data-dir for disposable TEST keys")
        serve(args.data_dir, args.launch)
    except (OSError, ValueError, KeyError, TypeError, metadata.PackageNotFoundError) as error:
        parser.exit(2, f"{error}\n")
    except KeyboardInterrupt:
        return
