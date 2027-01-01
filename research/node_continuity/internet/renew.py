"""Publish preapproved dual-family catalogs. Requires only public files."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import time

from cryptography.exceptions import InvalidSignature

from cryptogenesis import history, wallet
from cryptogenesis.codec import canonical
from cryptogenesis.wallet_network import inspect_profile
from cryptogenesis.wallet_storage import private_directory, private_lock
from qualification.unified_network import StandardCrypto
from .routebook import Routebook
from .routes import require


def renew(book, inbox, output, *, lab=False):
    """Choose a current endorsement and require strict generation continuity."""
    require(output.name == "routes.json" and not output.is_symlink(), "public routes.json required")
    previous = wallet.read_json(output) if output.exists() else None
    floor = book.verify(previous, lab, current=False) if previous else None
    retained = floor["generation"] if floor else 0
    selected, best = previous, floor
    generations = {retained: sha256(canonical(floor)).digest()}
    for path in sorted(inbox.glob("*.json")):
        candidate = wallet.read_json(path)
        body = book.verify(candidate, lab, current=False)
        if body["generation"] < retained or not body["issued"] <= time.time() < body["expires"]:
            continue
        book.verify(candidate, lab)
        if floor and body["issued"] < floor["issued"]:
            raise ValueError("catalog issuance rollback")
        fingerprint = sha256(canonical(body)).digest()
        require(generations.setdefault(body["generation"], fingerprint) == fingerprint,
                "conflicting catalog generation")
        if not best or body["generation"] > best["generation"]:
            selected, best = candidate, body
    require(selected, "no current endorsement")
    book.verify(selected, lab)
    if best["generation"] > retained:
        wallet.write_json(output, selected, replace=True)
    return dict(generation=best["generation"], expires=best["expires"], updated=best["generation"] > retained)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings", type=Path)
    parser.add_argument("pin")
    parser.add_argument("inbox", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    config = wallet.read_json(args.settings)
    require(sha256(canonical(config)).hexdigest() == args.pin and
            inspect_profile(config["profile"], config["pin"]) == "research", "untrusted TEST settings")
    require(config["profile"]["genesis"]["launch_profile"] == "pq-only-valueless-v1", "TEST only")
    history.require_dual_family_witnesses(config["profile"]["witness_policy"])
    book = Routebook(config, StandardCrypto())
    inbox = private_directory(args.inbox, "private inbox required", create=False)
    require(not inbox.resolve().is_relative_to(args.output.parent.resolve())
            and not args.output.resolve().is_relative_to(inbox.resolve()), "separate public directory")
    with private_lock(inbox / "renew.lock"):
        while True:
            try:
                print(canonical(renew(book, inbox, args.output)).decode(), flush=True)
            except (ValueError, KeyError, TypeError, OSError, InvalidSignature) as exc:
                print(canonical(dict(status="hold", error=type(exc).__name__)).decode(), flush=True)
                if not args.watch:
                    return 1
            if not args.watch:
                return 0
            time.sleep(30)


if __name__ == "__main__":
    raise SystemExit(main())
