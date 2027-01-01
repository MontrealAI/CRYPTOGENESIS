"""Repeat offline RC9 and R3.18 checks in fresh private workspaces on Debian 13.

python3 -IB qualify.py /path/to/checkout [--heights 20 64]
No controller, wallet, live service, input keys or operator directories.
The full-round valueless fixture is ephemeral and distinct from TEST-Y.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BASE = "e182f87cda44834c68e74d972fd1a9135703f575"
BUILD = "531461ada34801c945e6c947523819f7952b7063"
TREE = "aa705196d88ec4dc67a575dcff7818ef1a6c73fc"
WHEEL = "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa"
KITS = {"NODE": "faf81c4c45c502b249cbf57caf16f9ac77868c518bd2a54c83164b62922ccfd2",
        "WALLET": "2a9a83f9c25857b370888cd69c380bc118fee48c14c2395fd32ace73afdfa23c"}
DRILL = "13b595cac67847d98865700d9bcfb90fbf8c587a40113e111f5581c603190087"
SCRIPT = "research/genesis_test/constitutional_testnet/evolution_drill.py"
MANIFEST = "d4aa8a88632c19031c3fd48d68f1fd212e3c78aeabd5ee79d5682c4b882f863b"
READER = "ed882792f45e728f96b01c9829a1f6bba0d8b80f7751e41899fe1dfa356e02c4"
COLLECTION = "8a4b2a75c05b757fd295f2160a7e1658327094507abf8882c2b7252eec398ba8"
# The checkout supplies trusted source bytes. Pins are compared before running any kit code.


def check(value, name):
    if not value:
        raise ValueError(name)


def sha(raw):
    return sha256(raw).hexdigest()


def frozen(root):
    path = root / "docs/constitution/r3.18"
    raw, index = (path/"manifest.json").read_bytes(), (path/"collection-manifest.json").read_bytes()
    check(sha(raw) == MANIFEST and sha(index) == COLLECTION, "frozen manifests")
    data = json.loads(raw)
    verified, cases = {}, {}
    for entry in data["files"]:
        h = sha256()
        total = 0
        pieces = []
        for part in entry["parts"]:
            payload = (path/part["path"]).read_bytes()
            check(sha(payload) == part["sha256"] and len(payload) == part["bytes"], "frozen parts")
            h.update(payload)
            total += len(payload)
            if entry["edition"] == "reader-html":
                pieces.append(payload)
        check(h.hexdigest() == entry["sha256"] and total == entry["bytes"], "frozen edition")
        verified[entry["name"]] = h.hexdigest()
        if pieces:
            check(h.hexdigest() == READER, "reader pin")
            html = b"".join(pieces).decode()
            rows = re.findall(r'id="case-([^"]+)" tabindex="-1" data-entry="\1 · ([^"]+)">'
                              r'<div class="tag">Q\d+<span>HOLD</span>', html)
            cases = dict(rows)
            evidence = re.findall(r'id="evidence-([^"]+)" class="refs evidence" tabindex="-1">'
                                  r'<b>\1 · HOLD</b>', html)
            check(len(rows) == len(cases) == len(evidence) == 163 and set(cases) == set(evidence),
                  "R3.18 dispositions")
    mapping = json.loads((HERE/"case-links.json").read_bytes())
    check(mapping["reader_sha256"] == READER and mapping["decision"] == "HOLD", "crosswalk")
    for key, row in mapping["cases"].items():
        check(row["title"] == cases[key], key)
    return dict(sha256_manifest=MANIFEST, sha256_collection_manifest_only=COLLECTION, verified=verified,
                status=data["status"], all_on_hold=len(cases), crosswalk_entries=len(mapping["cases"]))


def extract(archives, role, work):
    name = f"SOVEREIGN-{role}-RC9-{BUILD[:12]}-TEST"
    raw = (archives / (name+".zip")).read_bytes()
    check(sha(raw) == KITS[role], role+" external digest")
    with ZipFile(BytesIO(raw)) as kit:
        directory = work / name
        names = kit.namelist()
        sums = kit.read(name+"/SHA256SUMS").decode().splitlines()
        pins = {line.split("  ", 1)[1]: line[:64] for line in sums}
        check(len(set(names)) == len(names) == len(sums)+1 and
              set(names) == {name+"/"+n for n in [*pins, "SHA256SUMS"]}, "kit inventory")
        for file, digest in pins.items():
            target = directory/file
            check(target.resolve().is_relative_to(directory), "member path")
            payload = kit.read(name+"/"+file)
            check(sha(payload) == digest, "member digest")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
    check((directory/"SOURCE").read_text().strip() == BUILD and
          (directory/"TREE").read_text().strip() == TREE, "source and tree")
    wheel, = directory.glob("*.whl")
    check(sha(wheel.read_bytes()) == WHEEL, "TEST wheel")
    return directory, wheel, len(pins)


def drill(root, work, py, node, size):
    lab = work / f"full-{size}"
    lab.mkdir()
    helper = node / "research/genesis_test/constitutional_testnet"
    fixture = lab / "evolution_drill.py"
    raw = ((root/SCRIPT).read_bytes() if (root/SCRIPT).is_file() else subprocess.check_output(
        ["git", "--no-lazy-fetch", "--no-replace-objects", "-C", root, "show", BASE+":"+SCRIPT]))
    check(sha(raw) == DRILL, "fixture source")
    fixture.write_bytes(raw)
    for name in ("authority_drill.py", "constitution-parity-register.json"):
        shutil.copyfile(helper/name, lab/name)
    source, manifest, target = lab/"source", lab/"manifest.json", lab/"restored"
    begin = monotonic()
    issued = json.loads(subprocess.check_output([py, "-IB", "-c",
        "import sys,runpy; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('evolution_drill',run_name='__main__')",
        lab, source, str(size)], cwd=lab).splitlines()[-1])
    seconds = round(monotonic()-begin, 3)
    (source/"pins.json").rename(manifest)
    pins = json.loads(manifest.read_bytes())
    pin = sha(manifest.read_bytes())
    check(issued["pins"] == pins and pins["height"] == size and issued["authorization"] == "NONE"
          and not issued["live_hours"] and len(issued["refused"]) == 11, "fixture scope")
    copy = lab/"copy"
    shutil.copytree(source, copy)
    shutil.rmtree(source)
    args = [py, "-IB", "-m", "cryptogenesis", "recover-test", "seals", "--manifest", manifest, "--sha256", pin]
    seals = copy/"seals.jsonl"
    with seals.open("rb") as stream:
        bad = lab/"incomplete"
        shutil.copytree(copy/"retained", bad/"retained")
        (bad/"seals.jsonl").write_bytes(stream.read(1024))
    error = subprocess.run([*args, bad, "--restore", lab/"rejected"], cwd=lab, capture_output=True)
    check(error.returncode == 1 and not error.stdout and
          error.stderr.strip() == b"CRYPTOGENESIS: incomplete or oversized record" and
          not (lab/"rejected/verified").exists(), "partial transport")
    first = json.loads(subprocess.check_output([*args, copy, "--restore", target], cwd=lab))
    shutil.rmtree(copy)
    cold = json.loads(subprocess.check_output([*args, target/"verified", "--cold"], cwd=lab))
    cost, repeat = first.pop("metrics"), cold.pop("metrics")
    check(cold == first and first["manifest_sha256"] == pin and cost["cold"], "cold replay")
    check(all(first[k] == pins[k] for k in ("chain","height","state","tip","bytes","sha256"))
          and first["receipt"]["id"] == pins["receipt"] and first["receipt"]["height"] == 1
          and first["receipt"]["chain_id"] == pins["chain"] and first["full_rounds"]
          and first["authorization"] == "NONE" and first["supply_atoms"] == 10**18
          and (first["handovers"], first["checkpoints"], first["transfers"]) == (2, 8, size-11),
          "historical result")
    return dict(height=size, full_rounds=True, transfers=first["transfers"], bytes=first["bytes"],
                handovers=first["handovers"], checkpoints=first["checkpoints"], formats=first["formats"],
                original_receipt_preserved=True, supply_atoms=str(first["supply_atoms"]),
                source_removed_before_restore=True, copy_removed_before_cold=True,
                incomplete_input_refused_without_publication=True, refused=issued["refused"],
                succession=issued["succession"], stream_sha256=pins["sha256"], manifest_sha256=pin,
                initial_receipt_id=pins["receipt"], generation_wall_seconds=seconds,
                restore_metrics=cost, separate_cold_metrics=repeat)


def run(root, heights):
    os.umask(0o077)
    report = dict(input_baseline=BASE, rc9_source=BUILD, rc9_tree=TREE, wheel_sha256=WHEEL,
                  kit_sha256=KITS, r318=frozen(root), authority="NONE", live=False,
                  independent_administration=False, installed={}, same_host_full_round_fixtures=[])
    report["sources"] = {name: sha((HERE/name).read_bytes())
                         for name in ("qualify.py", "readback.py", "case-links.json")}
    report["sources"][SCRIPT] = DRILL
    os.environ.pop("CRYPTOGENESIS_BUNDLED_LIBCRYPTO", None)
    os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = f"/usr/lib/{platform.machine()}-linux-gnu/libcrypto.so.3"
    directory = root/"docs/test-y"
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        for role in KITS:
            kit, wheel, total = extract(directory/"downloads", role, work)
            prefix = work/role
            subprocess.check_call([sys.executable, "-Im", "venv", prefix], cwd=work)
            py = prefix/"bin/python"
            subprocess.check_call([py, "-Im", "pip", "--isolated", "install", "--no-index",
                                   "--no-deps", "--no-compile", "-q", wheel], cwd=work)
            desktop = json.loads(subprocess.check_output([py, "-IB", kit/"check_desktop.py", wheel], cwd=work))
            check(desktop["cold_restart"] and desktop["held"] == 5 and desktop["local_submissions"] == 1
                  and not desktop["finality"] and desktop["verified_members"] == 1036, "desktop")
            history = json.loads(subprocess.check_output([py, "-IB", HERE/"readback.py", directory/"ledger"],
                                                         cwd=work))
            if role == "NODE":
                node, producer = kit, py
                report["test_y_historical"] = history
            else:
                check(report["test_y_historical"] == history, "paired readback differs")
            report["installed"][role] = dict(verified_members_in_kit=total, desktop=desktop,
                                            verified_history_signatures=history["signatures"])
        for size in heights:
            report["same_host_full_round_fixtures"].append(drill(root, work, producer, node, size))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--heights", type=int, nargs="*", default=[20])
    options = parser.parse_args()
    print(json.dumps(run(options.root.resolve(), options.heights), indent=2, sort_keys=True))
