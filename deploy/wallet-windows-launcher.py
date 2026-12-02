"""Run the installed wallet using its private runtime files."""

import os
from pathlib import Path
import sys


def main():
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root / "wallet"))
    for name in ("OPENSSL_CONF_INCLUDE", "OPENSSL_ENGINES", "OPENSSL_MODULES"):
        os.environ.pop(name, None)
    os.environ["OPENSSL_CONF"] = os.devnull
    os.environ["CRYPTOGENESIS_LIBCRYPTO"] = str(root / "python/libcrypto-3.dll")
    os.environ["CRYPTOGENESIS_LIBSODIUM"] = str(root / "native/libsodium.dll")
    if sys.argv[1:2] == ["--verify-update"]:
        from cryptogenesis.wallet_update import main as verify
        verify(sys.argv[2:])
    else:
        from cryptogenesis.wallet_app import main as wallet
        wallet(sys.argv[1:] or ["--launch"])


if __name__ == "__main__":
    try:
        main()
    except SystemExit as error:
        if error.code and sys.stderr is None:
            from ctypes import windll
            windll.user32.MessageBoxW(None, "The wallet could not open. See the operating guide.\n"
                "Le portefeuille n’a pas pu s’ouvrir. Consultez le guide d’utilisation.", "SOVEREIGN Ω Wallet", 0x10)
        raise
