"""Fresh-process checks of the two disposable browser journeys and their public proofs."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis.codec import canonical, loads
from qualification.verify_browser_interruption import included, require, snapshot, verify


def check_recovery(directory, report, source, interrupted):
    payment = report["certified_payment"]["id"]
    require(report["source"] == source and report["certificate_fixture"] is False
            and report["local_signer_http_requests"] == 0 and report["languages"] == ["en-CA", "fr-CA"]
            and report["interrupted_payment"] is interrupted
            and report["competing_tabs"] == (2 if interrupted else 1)
            and report["submitted_ids"] == [payment], "unexpected TLS browser journey")
    for name, field in (("registration", "registration"), ("receipt", "certified_payment")):
        require(canonical(loads(snapshot(directory / (name + ".json")))) == canonical(report[field]),
                "browser and native receipts differ")
    require(sha256(canonical(loads(snapshot(directory / "settlement.json")))).hexdigest()
            == report["payment_proof_sha256"], "unexpected browser proof digest")
    archive = report["aged_out_archive_verification"]
    def replay(path):
        return verify(path, report["profile_pin"], payment, report["recent_verified_at"],
                      archive_sha256=archive["archive_sha256"], archive_at=report["archive_verified_at"])

    checked = replay(directory)
    require(checked["final_tip"] == report["tip"] == archive["witnessed_tip"]
            and checked["through_height"] == report["height"] == 15
            and checked["payer_remaining"] == report["balance"]
            and checked["supply_before"] == report["supply_before"] == report["supply_after"]
            and checked["native_copies_of_payment"] == 1, "unreconciled browser result")
    rejected = []
    if interrupted:
        # Confirm the exact original failure as well as removal of native round
        # evidence from a disposable copy. Never mutate the published inputs.
        for record, height in ((report["registration"], 2), (report["certified_payment"], 3)):
            for wrong in (True, 100):
                try:
                    included(dict(record, admitted_height=wrong), {}, height)
                except ValueError as error:
                    require(str(error) == "unexpected fixture admission height", "unexpected receipt rejection")
                    rejected.append(f"admission-{height}-{wrong}")
                else:
                    raise ValueError("inconsistent admission accepted")
        with TemporaryDirectory() as temp:
            staged = Path(temp)
            for name in ("profile.json", "registration.json", "receipt.json", "settlement.json",
                         "blocks.jsonl", "blocks-15.jsonl", "checkpoint-15.json"):
                (staged / name).write_bytes(snapshot(directory / name, 8 * 1024 * 1024))
            (staged / "rounds").mkdir()
            seal = loads(snapshot(directory / "rounds/00000001.json"))
            seal.pop("prevotes")
            (staged / "rounds/00000001.json").write_bytes(canonical(seal))
            try:
                replay(staged)
            except ValueError as error:
                require(str(error) == "chained round certificate has missing or unexpected fields",
                        "unexpected native rejection")
                rejected.append("missing-first-prevotes")
            else:
                raise ValueError("incomplete native proof accepted")
    return dict(checked, historical=True, source=source, refused=rejected)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--interruption", action="store_true")
    args = parser.parse_args()
    verified = check_recovery(args.directory, json.loads(snapshot(args.report)), args.source, args.interruption)
    print(json.dumps(verified, indent=2, sort_keys=True))
