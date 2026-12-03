"""Reproduce the public watch card and the unsigned desktop handoff from published certificates."""

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from cryptogenesis.wallet_sdk import prepare_transfer_handoff
from qualification.mobile_watch import export
from sovereign_compute.proof_bundle import load_history


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    fixture = json.loads((HERE / "public-watch.json").read_bytes())
    raw = args.archive.read_bytes()
    if hashlib.sha256(raw).hexdigest() != fixture["archive_sha256"]:
        raise ValueError("published history archive differs from the retained SHA-256")
    with tempfile.TemporaryDirectory() as d, ZipFile(args.archive) as z:
        root = Path(d)
        (root / "genesis.json").write_bytes(z.read("genesis/genesis.json"))
        (root / "seals").mkdir()
        pins = fixture["checkpoint"]
        for height in range(1, pins["height"] + 1):
            name = f"seals/{height:08d}.json"
            (root / name).write_bytes(z.read(name))
        path = root / "account.watch"
        receipt = export(root, pins, fixture["account"], path)
        if (
            path.read_bytes() != fixture["watch"].encode("ascii")
            or receipt["watch_file_sha384"] != fixture["fingerprint"]
            or receipt["receive_address"] != fixture["receive_address"]
        ):
            raise ValueError("certified account export differs from the mobile fixture")
        ledger = load_history(root, pins)
        request = prepare_transfer_handoff(
            ledger, fixture["proposal"], fixture["account"]
        )
        if (
            request["request"]["transaction"]["payload"]["to"]
            != fixture["proposal"]["recipient"]
        ):
            raise ValueError("desktop did not reconstruct the same recipient")
    args.out.mkdir(parents=True, exist_ok=True)
    result = {
        "schema": "sovereign.mobile-watch.desktop-reference.v1",
        "release": fixture["published_release"],
        "history_sha256": fixture["archive_sha256"],
        "certified_checkpoint": pins,
        "snapshot": receipt,
        "unsigned_proposal": fixture["proposal"],
        "desktop_reconstructed": True,
        "transaction_submitted": False,
    }
    (args.out / "reference.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    print(
        "Replayed",
        pins["height"],
        "certificates; exact watch card and unsigned desktop review matched.",
    )


if __name__ == "__main__":
    main()
