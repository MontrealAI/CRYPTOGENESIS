"""Create a new directory of public TEST files for a static HTTPS mirror."""
import argparse
import os
from contextlib import closing
from pathlib import Path
import sqlite3
import time

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding

from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_storage import private_directory, private_lock
from .observer import read, seal
from .routes import announce, check, require


def snapshot(db, target):
    head = read(db, "head")
    require(head and read(db, "bundle")["statement"]["valid_until"] > time.time(), "no current checkpoint")
    target.mkdir(mode=0o700)
    (target / "seals").mkdir()
    for i in range(1, head["height"] + 1):
        (target / f"seals/{i:08d}.json").write_bytes(canonical(seal(db, i)))
    (target / "head.json").write_bytes(canonical(dict(height=head["height"], tip=head["tip"],
                                                     checkpoint=read(db, "bundle"))))


def identity(directory):
    private_directory(directory, "private discovery identity directory required")
    with private_lock(directory / "discovery.lock"):
        path = directory / "route.key"
        if not path.exists():
            with path.open("xb") as out:
                out.write(Ed25519PrivateKey.generate().private_bytes_raw())
                out.flush()
                os.fsync(out.fileno())
        require(not path.is_symlink() and path.stat().st_nlink == 1 and not path.stat().st_mode & 0o077,
                "private route key")
        return Ed25519PrivateKey.from_private_bytes(path.read_bytes())


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("settings", type=Path)
    p.add_argument("certificate", type=Path)
    p.add_argument("address")
    p.add_argument("target", type=Path)
    p.add_argument("--identity", type=Path, required=True)
    p.add_argument("--observer", type=Path)
    p.add_argument("--contacts", type=Path)
    args = p.parse_args()
    profile = loads(args.settings.read_bytes())["pin"]
    leaf = x509.load_pem_x509_certificate(args.certificate.read_bytes())
    require(not args.identity.resolve().is_relative_to(args.target.resolve()), "keep identity private")
    # Separate disposable discovery key, no wallet or validator signing material.
    row = announce(identity(args.identity), profile, args.address, 443, leaf.public_bytes(Encoding.DER),
                   "archive" if args.observer else "directory", int(time.time()), lifetime=86400)
    check(row, profile)
    peers = loads(args.contacts.read_bytes()) if args.contacts else []
    require(type(peers) is list and len(peers) <= 16, "referral page")
    for peer in peers:
        check(peer, profile)
    if args.observer:
        uri = (args.observer / "observer.db").resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.execute("BEGIN")
            require(read(db, "network") == profile, "wrong observer")
            snapshot(db, args.target)
    else:
        args.target.mkdir(mode=0o700)
    (args.target / "index.json").write_bytes(canonical(dict(self=row, peers=peers)))
    print(canonical(row).decode())


if __name__ == "__main__":
    main()
