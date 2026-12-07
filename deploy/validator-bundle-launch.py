"""Start the native operator or public archive verifier with the bundled runtime."""

import json
import os
from pathlib import Path
import sys


def main():
    root = Path(__file__).resolve().parent
    native = root / "native"
    for variable in ("OPENSSL_CONF_INCLUDE", "OPENSSL_ENGINES", "OPENSSL_MODULES", "CRYPTOGENESIS_LIBCRYPTO"):
        os.environ.pop(variable, None)
    os.environ["OPENSSL_CONF"] = os.devnull
    for variable, filename in (("CRYPTOGENESIS_BUNDLED_LIBCRYPTO", "libcrypto.so.3"),
                               ("CRYPTOGENESIS_LIBSODIUM", "libsodium.so")):
        library = native / filename
        if library.is_symlink() or not library.is_file():
            raise SystemExit(f"missing bundled runtime file {filename}")
        os.environ[variable] = str(library)

    sys.path.insert(0, str(root / "protocol"))
    args = sys.argv[1:]
    if not args or args == ["--help"]:
        print("usage: sovereign-validator {doctor|peer|verify-history} [options]")
        return
    command, *options = args
    if command == "peer":
        from qualification.live_peer import main as peer
        peer(options)
    elif command == "verify-history":
        from qualification.native_history import main as verify
        verify(options)
    elif command == "doctor" and not options:
        from cryptogenesis.crypto import OpenSSLCrypto
        from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS

        crypto = OpenSSLCrypto()
        probe = b"SOVEREIGN/native-validator/runtime-self-test/v1"
        for suite in PQ_ONLY_ALGORITHMS:
            key = crypto.generate(suite)
            if not crypto.verify(suite, key.public_key, crypto.sign(key, probe), probe):
                raise SystemExit(f"bundled runtime self-test failed for {suite}")
        manifest = json.loads((root / "validator-bundle.json").read_bytes())
        print(json.dumps({"source": manifest["source"], "openssl": crypto.version,
                          "python": sys.version.split()[0], "verified": sorted(PQ_ONLY_ALGORITHMS)}))
    else:
        raise SystemExit("choose doctor, peer or verify-history")


if __name__ == "__main__":
    main()
