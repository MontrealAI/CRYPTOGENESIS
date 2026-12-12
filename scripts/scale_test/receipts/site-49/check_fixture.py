"""Keyless correctness test using the retained 509-record slot 0 fixture.
Does not simulate a live site, time the route or produce a witness approval.
"""
from pathlib import Path
import sys
import json
from tempfile import TemporaryDirectory
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import site_reader as reader
from site_reader import cold, wallet, require, op


def check(source, directory):
    rules = json.loads(reader.PINS.read_bytes())
    fixture = rules["retained"][0]
    require(cold.digest(source) == fixture["pin"]["archive_sha256"]
            and source.stat().st_size == fixture["pin"]["archive_bytes"], "wrong retained TEST ZIP")
    require(cold.c.source_identity() == (rules["build"]["source"], rules["build"]["tree"]), "wrong tested checkout")
    with TemporaryDirectory(dir=directory) as scratch:
        work = Path(scratch)
        cut = work/"cut"
        with ZipFile(source) as z:
            for name in z.namelist():
                require(cold.PATH.fullmatch(name), "non-public TEST input")
                if (name == "genesis.json" or name.startswith("verified-feed/genesis-")
                        or name.startswith("seals/") and int(name.split("/")[1]) <= 415):
                    z.extract(name, cut)
        h414 = cut/"seals"/"00000414"
        parent = wallet.read_json(h414/"manifest.json")["anchor"]
        block = cold.c.proof_components.load(h414, "seal", parent)["seal"]["native_block"]["body"]
        prefix = dict(height=414, chain_id=block["chain_id"], tip=cold.ledger.block_id(block),
                      state_root=block["state_root"])
        outcome = Path("scripts/scale_test/receipts/cold-49/decode-0-outcome.json")
        prior = Path("scripts/scale_test/receipts/cold-49/measurements.json")
        require(cold.digest(prior) == rules["evidence"]["measurements_sha256"] and
                cold.digest(outcome) == json.loads(prior.read_bytes())["files"][outcome.name],
                "changed historical checkpoint")
        end = wallet.read_json(outcome)["prefix"]
        require(end["height"] == 415 and end["tip"] == fixture["isolated_tip"], "wrong retained cut")
        zipped = work/"cut.zip"
        pin = cold.pack(cut, zipped)
        arm = dict(prefix=prefix, checkpoint=end, pin=pin, attempt_sha256=op.FP(["offline", end]))
        phases = []
        reader.isolated_restore(zipped, work/"readback", arm, phases.append)
        restored = wallet.read_json(work/"readback"/"outcome.json")
        require(restored["checkpoint"] == end and restored["feed_records"] == 0
                and restored["native_signer"] is False and phases == list(cold.STEPS), "wrong offline recovery")
        return dict(offline_only=True, signed_fixture_sha256=cold.digest(source), prefix=prefix, checkpoint=end,
                    keyless_inventory_sha256=pin["backup_sha256"], phases=phases,
                    foreign_proof_records=0, native_signer=False, stage_pass=False, live_credit=0)


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, sort_keys=True))
