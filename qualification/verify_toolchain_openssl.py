"""Verify that the Linux toolchain's CLI and CPython load the selected OpenSSL build."""
import json
from pathlib import Path
import ssl
import subprocess
import sys


def verify(prefix):
    expected = "3.5.10"
    cli = subprocess.check_output([prefix / "bin/openssl", "version"], text=True).strip()
    python_ssl = ssl.OPENSSL_VERSION
    # OpenSSL 3.5.10 encodes the patch in the fourth member of CPython's legacy five-part tuple.
    # The exact runtime number comes directly from the library used by Python's ssl module.
    number = ssl.OPENSSL_VERSION_NUMBER
    libraries = {f"lib{name}.so.3" for name in ("ssl", "crypto")}
    expected_paths = {(prefix / "lib" / name).resolve() for name in libraries}
    loaded = set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        columns = line.split(maxsplit=5)
        if len(columns) == 6 and Path(columns[5]).name in libraries:
            loaded.add(Path(columns[5]).resolve())
    result = {"cli": cli, "python_ssl": python_ssl, "python_runtime_number": hex(number),
              "loaded_libraries": sorted(str(path) for path in loaded)}
    print(json.dumps(result, sort_keys=True), flush=True)
    if (cli.split()[:2] != ["OpenSSL", expected] or python_ssl.split()[:2] != ["OpenSSL", expected]
            or number != 0x305000A0 or loaded != expected_paths):
        raise SystemExit("toolchain OpenSSL version or loaded shared-library paths differ")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
