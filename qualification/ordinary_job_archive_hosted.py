"""Write a compact receipt for a separately pinned, installed-wheel terminal Job replay."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from qualification import ordinary_job_archive as ordinary, ordinary_job_archive_scale as scale
from qualification import ordinary_job_archive_witness as witness, sponsor_bound_capacity as previous
from qualification.unified_network import StandardCrypto

OLD_SOURCE = "3cd4377bb0c65587df09ceed83e7c65a2759f845"
OLD_BYTES = 53280846
OLD_SHA = "788e476cd00bcd54abb158461f1d561941f8385f139a95c047d63e0e95b8ba9d"
HEAD_SHA = "3399fd0ed18c1a40795b533980d8ffa09cb124b4c6e41a8d5a90d2ee28af34bf"
ARCHIVED_SHA = "c5a0ba85285e7e014a8c4f9ec419a205c34acbc4e6209954cd4b7f8fa1d844ac"


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def installed_wheel(wheel):
    installed = Path(ordinary.__file__).resolve().parents[1]
    packages = {"cryptogenesis", "qualification", "sovereign_compute"}
    with ZipFile(wheel) as archive:
        names = [name for name in archive.namelist() if name.split("/")[0] in packages and not name.endswith("/")]
        required = {module.__file__ for module in (ordinary, scale, witness, previous)}
        if not all(Path(name).resolve().relative_to(installed).as_posix() in names for name in required):
            raise ValueError("supplied wheel omits an executing qualification module")
        for name in names:
            if (installed / name).read_bytes() != archive.read(name):
                raise ValueError("installed program differs from the wheel at " + name)
    return {"sha256": sha(wheel), "compared_members": len(names)}


def verify(root, pins, source, wheel, prior_pins, backend, output, prior_archive=None):
    executed = installed_wheel(wheel)
    output.mkdir(mode=0o700)
    small = ordinary.verify(root / "terminal", wallet.read_json(pins / "terminal.json"), source, backend)
    large = scale.run(root / "scale", pins / "scale.json", source, backend)
    controls = witness.verify(root / "terminal", wallet.read_json(pins / "terminal.json"), backend)
    compared = {"status": "not supplied"}
    if prior_archive is not None:
        head, archived = prior_pins / "257-head.json", prior_pins / "257-archived-head.json"
        if (prior_archive.stat().st_size != OLD_BYTES or sha(prior_archive) != OLD_SHA
                or sha(head) != HEAD_SHA or sha(archived) != ARCHIVED_SHA):
            raise ValueError("optional predecessor archive or independently committed head pin differs")
        with ZipFile(prior_archive) as incoming:
            incoming.extractall(output / "previous")
        prior = previous.verify(output / "previous/history", wallet.read_json(head), wallet.read_json(archived),
                                OLD_SOURCE, 257, backend)
        compared = {"status": "replayed", "archive_sha256": OLD_SHA, "head": prior["head"], "jobs": prior["cohort"],
                    "funded": prior["funded"], "paid": prior["paid"], "refunded": prior["refunded"], "fees": prior["native_fees"]}
        if (compared["head"]["height"], compared["jobs"], compared["funded"], compared["paid"], compared["refunded"],
            compared["fees"]) != (523, 257, 1090, 4, 1086, 1560):
            raise ValueError("the optional predecessor differs from its independently measured accounting")
    receipts = {"small": small, "scale": large, "witness": controls}
    for name, data in receipts.items():
        wallet.write_json(output / "receipts" / (name + ".json"), data)
    report = {"schema": "sovereign.hosted-ordinary-job-archive-research.v1", "source": source, "wheel_sha256": executed["sha256"],
        "compared_installed_members": executed["compared_members"],
        "pins_sha256": {name: sha(pins / (name + ".json")) for name in ("terminal", "scale")},
        "native_receipts_sha256": {key: sha(output / "receipts" / (key + ".json")) for key in receipts},
        "scale_head": large["head"], "fixed_reservation": large["reservation"], "boundary": large["marks"],
        "distinct_jobs": large["distinct_funded"], "next_refused": large["tested_next"],
        "amounts": {key: large[key] for key in ("funded", "paid", "refunded", "fees")},
        "native_supply": large["native_supply"], "exact_asset_qualification": small["dependent_asset"]["asset_qualification"],
        "recovery_head": controls["head"], "witness_threshold": controls["threshold"], "optional_predecessor": compared,
        "scope": "Fresh, bounded, common-admin valueless research only."}
    wallet.write_json(output / "receipts/native-research-receipt.json", report)
    return report


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("--history", required=True, type=Path)
    ap.add_argument("--pins", required=True, type=Path)
    ap.add_argument("--source", required=True)
    ap.add_argument("--wheel", required=True, type=Path)
    ap.add_argument("--prior-pins", required=True, type=Path)
    ap.add_argument("--prior-archive", type=Path)
    ap.add_argument("--libcrypto", required=True)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    report = verify(args.history, args.pins, args.source, args.wheel, args.prior_pins,
                    StandardCrypto(memory_library=args.libcrypto), args.output, args.prior_archive)
    print(canonical(report).decode())


if __name__ == "__main__":
    main()
