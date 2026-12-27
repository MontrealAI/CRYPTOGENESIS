"""Verify an existing, independently trusted RC7 TEST installation using a disposable profile."""
from argparse import ArgumentParser
from http.client import HTTPConnection
from importlib.metadata import distribution
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

SOFTWARE = "629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136"
WHEEL = "7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b"


def require(ok):
    if not ok:
        raise ValueError("TEST check failed")


def receipt():
    root = Path(sys.prefix).resolve()
    require(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize)
    require(root.name == "wallet" and sys.prefix != sys.base_prefix)
    require(os.name == "nt" or os.geteuid() != 0)
    for marker in ("INCOMPLETE", ".installing"):
        require(not os.path.lexists(root.parent / marker))
    choices = [root.parent / name for name in ("installation.json", "INSTALLED.json")]
    path, = [p for p in choices if os.path.lexists(p)]
    require(path.is_file() and not path.is_symlink())
    data = json.loads(path.read_bytes())
    key = "software" if path.name == "installation.json" else "source"
    require(data[key] == SOFTWARE and data["authority"] == "NONE" and data["live"] is False)
    record = data["wallet"]
    require(record["wheel_sha256"] == WHEEL and record["cold_restart"] is True
            and record["held"] == 5 and record["live"] is False
            and record["authority"] == "NONE" and record["platform"] == sys.platform)
    package = distribution("cryptogenesis-omega-constitutional-test")
    require(record["version"] == package.version == "8.8.8rc7")
    assets = Path(package.locate_file("cryptogenesis/wallet_web")).resolve(strict=True)
    require(assets.is_relative_to(root))
    return assets


def start(profile, assets):
    with subprocess.Popen([sys.executable, "-IB", "-m", "cryptogenesis.wallet_app",
                           "--data-dir", profile], cwd=profile.parent,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as child:
        try:
            ready = Queue()

            def origin():
                # Discard the private fragment immediately. Never log a session URL.
                ready.put(child.stdout.readline(1024).split(b"#", 1)[0].strip())

            Thread(target=origin, daemon=True).start()
            url = urlsplit(ready.get(timeout=45).decode("ascii"))
            require(url.scheme == "http" and url.hostname == "127.0.0.1" and url.port and url.path == "/")
            for route, expected in assets.items():
                client = HTTPConnection("127.0.0.1", url.port, timeout=12)
                try:
                    client.request("GET", route)
                    response = client.getresponse()
                    require(response.status == 200 and response.read() == expected
                            and response.getheader("Cache-Control") == "no-store")
                finally:
                    client.close()
            require(child.poll() is None and (profile / "vault").is_dir() and (profile / "network").is_dir())
        finally:
            if child.poll() is None:
                child.terminate()
            try:
                child.wait(15)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                raise


def main():
    parser = ArgumentParser(description="Disposable offline TEST only / Essai local temporaire")
    parser.add_argument("--fr", action="store_true", help="Français")
    fr = parser.parse_args().fr
    os.umask(0o077)
    phase = ("Run -IB with the installed RC7 TEST wallet Python. Check the installation receipt.",
             "Utilisez -IB avec le Python du portefeuille TEST installé. Vérifiez le reçu.")
    try:
        folder = receipt()
        assets = {route: (folder / name).read_bytes() for route, name in
                  [("/", "index.html"), ("/wallet.js", "wallet.js"), ("/wallet.css", "wallet.css"),
                   ("/scan-qr.js", "scan-qr.js")]}
        phase = ("Check OpenSSL 3.5+, libsodium and the provider paths in the guide.",
                 "Vérifiez OpenSSL 3.5 ou plus récent, libsodium et les chemins indiqués dans le guide.")
        from cryptogenesis.crypto import OpenSSLCrypto
        report = OpenSSLCrypto().doctor()
        require(report["ok"] and {r["algorithm"] for r in report["algorithms"] if r["ok"]} ==
                {"ed25519", "ml-dsa-65", "slh-dsa-sha2-128f"})
        phase = ("Check local startup, private temporary storage and loopback availability.",
                 "Vérifiez le démarrage local, le dossier temporaire privé et la boucle locale.")
        with TemporaryDirectory() as work:
            profile = Path(work).resolve() / "Essai privé"
            for _ in range(2):
                start(profile, assets)
    except Exception:
        raise SystemExit(("ARRÊT · " if fr else "STOP · ") + phase[int(fr)]) from None
    print("TEST réussi · 3 algorithmes, 2 démarrages et 8 lectures locales. Aucun paiement."
          if fr else "TEST passed · 3 algorithms, 2 starts and 8 local reads. No payment.")


if __name__ == "__main__":
    # Windows pipes and redirected logs can default to the local code page.
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    main()
