"""Start the desktop wallet with its authenticated, private runtime."""

import json
import os
from pathlib import Path
import platform
import sys


def _require_file(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("the installed wallet runtime is missing a bundled file")
    return str(path)


def main():
    resources = Path(__file__).resolve().parent
    release = json.loads((resources / "desktop-release.json").read_text(encoding="utf-8"))
    sys.path.insert(0, str(resources / "wallet"))
    native = resources.parent / "Frameworks/native" if sys.platform == "darwin" else resources / "native"
    if sys.platform == "darwin":
        library = native / "libcrypto.3.dylib"
        sodium = native / "libsodium.dylib"
    elif os.name == "nt":
        library = resources / "python/libcrypto-3.dll"
        sodium = native / "libsodium.dll"
    else:
        library = native / "libcrypto.so.3"
        sodium = native / "libsodium.so"
    for name in ("OPENSSL_CONF_INCLUDE", "OPENSSL_ENGINES", "OPENSSL_MODULES"):
        os.environ.pop(name, None)
    os.environ["OPENSSL_CONF"] = os.devnull
    os.environ["CRYPTOGENESIS_LIBCRYPTO" if os.name == "nt" else "CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = _require_file(library)
    os.environ["CRYPTOGENESIS_LIBSODIUM"] = _require_file(sodium)

    if sys.argv[1:] == ["--self-test"]:
        from cryptogenesis.crypto import ALGORITHMS, OpenSSLCrypto, _sodium
        crypto = OpenSSLCrypto()
        probe = b"SOVEREIGN desktop installation self-test v1"
        for algorithm in ALGORITHMS:
            key = crypto.generate(algorithm)
            signature = crypto.sign(key, probe)
            if not crypto.verify(algorithm, key.public_key, signature, probe):
                raise RuntimeError("the bundled cryptographic provider could not verify a signature")
        library_version = _sodium().sodium_version_string
        import ctypes
        library_version.restype = ctypes.c_char_p
        print(json.dumps({"source": release["source"], "target": release["target"], "sequence": release["sequence"],
                          "machine": platform.machine(), "python": platform.python_version(), "openssl": crypto.version,
                          "libsodium": library_version().decode("ascii"), "validated": list(ALGORITHMS)}))
    elif sys.argv[1:2] == ["--verify-update"]:
        from cryptogenesis.wallet_update import main as verify
        verify(sys.argv[2:])
    else:
        from cryptogenesis.wallet_app import main as wallet
        wallet(sys.argv[1:] or ["--launch"], desktop=(resources, release))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, SystemExit) as error:
        if os.name == "nt" and sys.stderr is None and getattr(error, "code", 1):
            from ctypes import windll
            windll.user32.MessageBoxW(None, "Reopen the installer to repair SOVEREIGN Wallet.\n"
                "Rouvrez le programme d’installation pour réparer le portefeuille SOVEREIGN.",
                "SOVEREIGN Wallet", 0x10)
        raise
