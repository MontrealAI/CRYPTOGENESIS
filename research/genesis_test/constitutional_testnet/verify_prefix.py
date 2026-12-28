"""Verify three historical transfer prefixes with the installed TEST reader.

In a private Linux/POSIX TEST venv, use the reviewed RC9 wheel, the unmodified
Evidence directory and an absent output path on a local filesystem:
    python -IB verify_prefix.py EVIDENCE RC9_WHEEL NEW_PRIVATE_DIRECTORY

Contrôle hors ligne de trois instantanés TEST avec le lecteur RC9 installé.
Fournir le dossier Evidence, le paquet vérifié et un nouveau dossier privé.
This fixture uses block certificates only. It neither signs nor resubmits.
"""
from argparse import ArgumentParser
from hashlib import file_digest, sha256
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from zipfile import ZipFile

WHEEL = "af1b3aec86a122289c357ae85c63396550c3b21bd0a4070e62ace4fa086fd22d"
# SHA-256 of the externally retained fixture.json and audit-H.json pairs.
PINS = {
    64: ("6b1199082fcee04206de9ebb78faa454d956a81a762ed0cc95b80405583073df",
         "86e06dd9ae08dcdad010b2b10d21a2eb4aa4bfa21d64525596173d443e75fc18"),
    512: ("1daea351d8753e19087fe62d09905ea469ad764a126c49c3faf92414af06b78a",
          "e5ca56e2c8a82de57feafb2e67f41264f885067ec81e22e3772a2a88e5e81a52"),
    1280: ("13085fdbe760bd69e3d08a901c30367195dfa1c3ec159790a5f720a5d350c463",
           "0e4f5abbc41524aaa9c16663cc971e38f1b5390c4270af9ea9043d2a41414df0"),
}
DEFERRED = "08d3bf6c8cb251f8814a078075f9c5da80f589b7a59ac7217fe16656fb09d129"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def installed(wheel):
    require(sys.flags.isolated and sys.prefix != sys.base_prefix, "run with -I inside a TEST venv")
    require(digest(wheel) == WHEEL, "RC9 wheel differs")
    dist = distribution("cryptogenesis-omega-constitutional-test")
    require(dist.version == "8.8.8rc9", "wrong TEST version")
    count = 0
    with ZipFile(wheel) as archive:
        for name in archive.namelist():
            if name.startswith(("qualification/", "cryptogenesis/", "sovereign_compute/")):
                target = Path(dist.locate_file(name)).resolve()
                require(target.is_relative_to(Path(sys.prefix).resolve()), "outside venv")
                require(target.read_bytes() == archive.read(name), "installed file differs: " + name)
                count += 1
    require(count > 0, "empty wheel")
    return dict(version=dist.version, sha256=WHEEL, application_files_compared=count)


def command(folder, module, *args, refusal=None):
    process = subprocess.run([sys.executable, "-IB", "-m", module, *args],
                             capture_output=True, cwd=folder, text=True)
    if refusal:
        require(process.returncode == 1 and not process.stdout and
                process.stderr.strip() == "CRYPTOGENESIS: " + refusal,
                "expected only " + refusal + ", received " + process.stderr[-400:])
        return refusal
    require(process.returncode == 0, process.stderr[-600:] or "CLI failed")
    return json.loads(process.stdout)


def run(evidence, wheel, work):
    info = installed(wheel)
    work.mkdir(mode=0o700)
    rows, failures = [], []
    first = None
    for version, (height, (pin, audit_pin)) in enumerate(PINS.items(), 1):
        source = evidence / "grown" / str(height)
        manifest = source / "fixture.json"
        raw = manifest.read_bytes()
        audit = (evidence / "index" / f"audit-{height}.json").read_bytes()
        require(sha256(raw).hexdigest() == pin and sha256(audit).hexdigest() == audit_pin, "unapproved fixture")
        snapshot, report = json.loads(raw), json.loads(audit)
        require(snapshot == report["snapshot"] and snapshot["deferred"] == DEFERRED, "different history")
        require(snapshot["height"] == height and report["policy_version"] == version, "unexpected era")
        target = work / f"restore-{height}"
        verified = target / "verified"
        args = ["--manifest", manifest, "--sha256", pin]
        expected = ["--expect-unsettled", DEFERRED] if height < 1280 else []
        launch = ["cryptogenesis", "recover-test", "transfers"]
        start = monotonic()
        result = command(work, *launch, source, *args, "--restore", target, *expected)
        elapsed = round(monotonic() - start, 4)
        timing = result.pop("metrics")
        require("cold" in timing, "missing installed cold readback")
        require(result["full_rounds"] is False and result["authorization"] == "NONE" and
                result["manifest_sha256"] == pin and result["height"] == height and
                result["handovers"] == version-1, "wrong scope, height or witness count")
        for key in ("chain", "sha256", "tip"):
            require(result[key] == snapshot[key], key)
        for key, name in (("transfers", "receipts"), ("balances", "balances"), ("state", "state_root"),
                          ("fees", "fees"), ("supply_atoms", "total_atoms"), ("checkpoints", "retained_records"),
                          ("first_envelope", "first_envelope"), ("index_sha256", "index_sha256"),
                          ("deferred", "matched_deferred_at")):
            require(result[key] == report[name], key)
        observation = "absent from verified prefix" if expected else "settled"
        require(result["deferred_observation"] == observation, "unexpected settlement")
        index = verified / "receipts.jsonl"
        with index.open("rb") as stream:
            h, block, _, tx = json.loads(stream.readline())
        receipt = dict(id=tx, height=h, block_id=block, chain_id=snapshot["chain"], state="verified")
        if first is None:
            first = receipt
        require(h == 1 and tx == report["first_envelope"] and first == result["receipt"] == receipt,
                "original receipt changed")
        require(digest(index) == report["index_sha256"], "installed receipt index differs")
        # Give the installed checker the freshly recovered indexes, never the old index files.
        os.link(index, work / f"{height}.jsonl")
        with (work / f"audit-{height}.json").open("xb") as out:
            out.write(audit)
        rows.append(dict(height=height, manifest=pin, audit=audit_pin, history=result["sha256"],
                         index=result["index_sha256"], observation=observation, handovers=version-1,
                         supply_atoms=result["supply_atoms"], fee_atoms=result["fees"], bytes=result["bytes"],
                         restore_and_cold_seconds=elapsed, metrics=timing))
        if height == 64:
            # Test the public --cold entry separately, including exact flag propagation.
            cold = command(work, *launch, verified, *args, "--cold", *expected)
            rows[-1]["explicit_cold"] = cold.pop("metrics")
            require(result == cold, "different standalone cold read")
            for label, options, error in [
                ("default", [], "missing deferred settlement"),
                ("wrong", ["--expect-unsettled", tx], "different deferred envelope"),
            ]:
                refused = work / ("refused-" + label)
                failures.append(command(work, *launch, source, *args, "--restore", refused, *options, refusal=error))
                require(not (refused / "verified").exists(), "published refused recovery")
        print("Verified historical transfer height", height, file=sys.stderr, flush=True)

    growth = command(work, "qualification.v888_evidence.check_growth", work)
    require(growth["unique_payments"] == growth["deferred_at"] == 1280 and
            growth["final_atoms"] == 10**18 and growth["fee_atoms"] == 11520 and
            growth["authorization"] == "NONE", "wrong historical accounting")
    terminal = work / "restore-1280" / "verified"
    manifest = evidence / "grown" / "1280" / "fixture.json"
    failures.append(command(work, "cryptogenesis", "recover-test", "transfers", terminal,
                            "--manifest", manifest, "--sha256", PINS[1280][0], "--cold",
                            "--expect-unsettled", DEFERRED, refusal="deferred envelope already settled"))
    return dict(scope="historical native TEST transfers only, no consensus round replay",
                wheel=info, script_sha256=digest(Path(__file__)), snapshots=rows,
                deferred_envelope=DEFERRED, original_receipt=first, growth=growth,
                expected_refusals=failures, status="PASS", authorization="NONE", live_qualification="HOLD")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for name in ("evidence", "wheel", "work"):
        parser.add_argument(name, type=Path)
    ns = parser.parse_args()
    os.umask(0o077)
    print(json.dumps(run(ns.evidence.absolute(), ns.wheel.absolute(), ns.work.absolute()), sort_keys=True))
