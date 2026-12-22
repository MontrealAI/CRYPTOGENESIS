"""Read-only identity check for the previously qualified inactive TEST package."""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import sys

PINS = {
    "community-00001-TEST.tar": (
        "69f116de1b1074b375feb47b5bb2b069e3a868fdca39e30756b659be6fcaf2ef", None),
    "sovereign-validator-TEST.tar.gz": (
        "a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33", None),
    "Community-00001-Continuity.tar": (
        "0e4bba5d7b7de83ea63f510c385b4410a08b398c80abeb190db18aa58df669c4", 52592640),
}

def verify_file(path, expected_hash, expected_size=None):
    """Hash a regular file only, without extracting or executing anything."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as handle:
            info = os.fstat(handle.fileno())
            if not stat.S_ISREG(info.st_mode):
                return False, "not a regular file"
            if expected_size is not None and info.st_size != expected_size:
                return False, "wrong byte length"
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
            if digest != expected_hash:
                return False, "SHA-256 mismatch"
            return True, "SHA-256 matches"
    except OSError:
        return False, "missing, unreadable or unsupported file"

def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Verify known inactive Community TEST artifact bytes. No deployment, extraction, signing, or network access.")
    parser.add_argument("directory", nargs="?", default="/inputs",
                        help="directory containing the named artifacts (default /inputs)")
    parser.add_argument("--artifact", choices=tuple(PINS),
                        help="verify just one named artifact; default requires all three")
    args = parser.parse_args(argv)
    names = (args.artifact,) if args.artifact else tuple(PINS)
    all_ok = True
    for name in names:
        digest, size = PINS[name]
        ok, detail = verify_file(Path(args.directory) / name, digest, size)
        print(f"{'PASS' if ok else 'FAIL'}: {name}: {detail}")
        all_ok &= ok
    print("Byte identity only. Verify published input attestations separately. "
          "The continuity archive has no independent publisher attestation. "
          "No field or public-opening acceptance implied.")
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
