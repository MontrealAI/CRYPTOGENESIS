"""Compare the bytes served by the SOVEREIGN Pages site with the reviewed public explorer."""

import argparse
import hashlib
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

from verify_explorer_snapshot import FILES, verify


def inspect(directory, base_url):
    for name in sorted(FILES):
        expected = (directory / name).read_bytes()
        request = Request(base_url.rstrip("/") + "/" + name,
                          headers={"Accept-Encoding": "identity", "Cache-Control": "no-cache"})
        with urlopen(request, timeout=10) as response:
            data = response.read(len(expected) + 1)
        if data != expected:
            raise ValueError(f"{name} differs from reviewed source (expected SHA-256 "
                             f"{hashlib.sha256(expected).hexdigest()})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--base-url", default="https://montrealai.github.io/CRYPTOGENESIS/")
    args = parser.parse_args()
    verify(args.directory)
    for attempt in range(12):
        try:
            inspect(args.directory, args.base_url)
        except (OSError, ValueError) as exc:
            print(f"Readback {attempt + 1}/12: {exc}", file=sys.stderr, flush=True)
            if attempt == 11:
                raise SystemExit(1) from exc
            time.sleep(10)
        else:
            print(f"Verified all {len(FILES)} published files at {args.base_url}", flush=True)
            return


if __name__ == "__main__":
    main()
