"""Replay pinned public transport controls. Never start a worker or claim stage credit."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import subset_evidence as capture
import subset_replay as replay
from subset_evidence import digest, require

# The old smoke ZIP has one selected seal per height. It cannot supply alternatives.
SMOKE = "638e6f38d7d2d0bdd9f0004aed3fb46404233a4559298a737ec98a7070e840c0"
SELECTED = "b05eee44853cf8430dce39eeb7b39c0f9252ebaefb67b2688f2bde1e5d9f3961"
PREFIXES = {
    "70dce0854ad9863b6e141833a1a5e07ded1e88cc00aa2470316bdfb355656fc1":
        (33, 98, 33, "97b8cca1dd4fedc9805b8a4e65bf56ca9d316fd755fc3b8810f1c3f803563469"),
    "d01230654d070872b9fa6ec78b277693bd5923f90d61e9af212b6829bab61407":
        (30, 91, 32, "0cbd10431b6494a11ef3facd8d86564d511075621b7e4c8e846d66a489b237f9"),
}
SEGMENT = 1 << 20


def selected(source, root, pool):
    require(digest(source) == SMOKE, "expected #184 public smoke artifact 16618525921")
    with ZipFile(source) as archive:
        for member in archive.infolist():
            key = member.filename
            if member.is_dir() or not (key.startswith("smoke/native/seals/") or
                    key in ("smoke/native/report.json", "smoke/native/genesis.json")):
                continue
            dest = root / Path(key).relative_to("smoke/native")
            require(dest.resolve().is_relative_to(root), "bad control path")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as src, dest.open("xb") as dst:
                shutil.copyfileobj(src, dst)
    report = replay.committee_evidence.read(root / "report.json")
    require(report["checkpoint"]["height"] == 47, "unexpected control height")
    budget = report["shared_certified_proof_reservation_bytes"]
    parent = replay.StandardNativeLedger(replay.wallet.read_json(root / "genesis.json"))
    pool.mkdir()
    capture.SharedProofReservation.create(pool, budget)
    peers = SimpleNamespace(archive=root, public_pool=pool, chain=parent,
                            receipts=report["blocks"], public_proof_reservation=budget)
    with (capture.capture_adapter(SEGMENT), capture.profile.capture(peers),
          closing(capture.SharedProofReservation(pool, budget)) as store):
        for height, row in enumerate(report["blocks"], 1):
            anchor = capture.proofs.anchor(parent)
            packet = capture.proofs.load(root / "seals" / f"{height:08d}", "seal", anchor)
            parent = replay.verify_certified(parent, packet["seal"])
            require(row["checkpoint"] == replay.checkpoint(parent), "signed checkpoint mismatch")
            store.publish(pool.parent / f"copy-{height}", capture.proofs.prepare(packet, "seal", anchor))
    return SELECTED, (47, 47, 0)


def rejected(operation, expected):
    try:
        operation()
    except ValueError as exc:
        require(str(exc) == expected, "wrong refusal")
    else:
        raise ValueError("accepted invalid control")


def interrupted(source, root, pool):
    pin = digest(source / capture.FOLDER / "manifest.json")
    require(pin in PREFIXES, "unknown diagnostic prefix")
    height, count, alternatives, expected = PREFIXES[pin]
    rejected(lambda: replay.replay(source, pin), "noncanonical or interrupted campaign")
    replay.restore(source, pin, pool, partial=True)
    for name in ("local-runtime-samples.jsonl", "public-retention.json", "genesis.json"):
        shutil.copyfile(source / name, root / name)
    shutil.copytree(source / "seals", root / "seals")
    require(capture.export(pool, root, SEGMENT) == expected, "changed segments")
    return expected, (height, count, alternatives)


def control(source):
    partial = source.is_dir()
    with TemporaryDirectory() as temp:
        pool, root = Path(temp) / "pool", Path(temp) / "control"
        root.mkdir()
        build = interrupted if partial else selected
        pin, expected = build(source, root, pool)
        shutil.rmtree(pool)
        result = replay.replay(root, pin, partial=partial)
        require(result["qualification_credit"] is False and result["complete"] is not partial
                and (result["checkpoint"]["height"], result["manifests"],
                     result["differing_from_selected"]) == expected, "wrong public history")
        # Change only the disposable output, never the input archive.
        with (root / capture.FOLDER / "000001.bin").open("r+b") as stream:
            byte = stream.read(1)
            stream.seek(0)
            stream.write(bytes([byte[0] ^ 1]))
        rejected(lambda: replay.replay(root, pin, partial=partial), "segment mismatch")
        return dict(scope="interrupted prefix" if partial else "selected historical seals only",
                    corrupted_segment_refused=True, parts=len(list((root / capture.FOLDER).glob("*.bin"))),
                    **result)


if __name__ == "__main__":
    require(sys.flags.isolated and __debug__ and len(sys.argv) == 2,
            "use installed python -IB subset_controls.py SMOKE_ZIP_OR_EXTRACTED_NATIVE_DIRECTORY")
    print(json.dumps(control(Path(sys.argv[1])), sort_keys=True))
