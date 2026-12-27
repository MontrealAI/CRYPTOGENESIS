"""Check #357 GitHub Actions bundles offline. Never install, extract or authorize.

Download each numbered artifact as ID.zip and run
    python3 -IB readback_357.py DIRECTORY [--source AUTHENTICATED_CHECKOUT]
A digest check binds these exact CI summaries, not the underlying field state.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

HEAD = "478c8d7c9a52ed2b8c90e88efc44dd41636feff1"
STOCK = "f7cd5edd2b927041df41a9d539f809f12424e3ea"
# GitHub workflow 51972909038. This is a versioned record, never "latest".
PINS = {
    "integrated": (17921457921, 4981, "bd75f7bdcfa48fff87e1f716c2e6676f26266887047504bb6b2671e3c7e47164"),
    "monetary": (17921537723, 2307, "54a50d6202ac0ab610eaa1d95f3ae260bd91fe08a78d3d54c871383299a3892e"),
    "ipfs": (17921547449, 1211, "6bf163e3171a0e224c9e1620ceb0a641ea66093c93f3e9094b54d97548968dde"),
    "productive": (17921588206, 1131, "05aabce950dc72ff240b3937facc1d3c95946297b3592b19e5433d681e2bab62"),
    "browser": (17922071053, 1293, "6e4154e15c832ca4f782b484998ffd604b20cc5c5c638eb60ef2620672c9a617"),
}
EXTRA = {
    "integrated": {"image.txt", "outstanding.json"},
    "monetary": {"stack-fixture-receipt.json", "stock-governance.log"},
}
ALLOCATIONS = {"frontier-reserve": 5000, "network-security": 2000, "ecosystem": 1500,
               "treasury": 978, "founder": 522}


def require(condition, label):
    if not condition:
        raise ValueError(label)


def read(folder, name):
    artifact, length, expected = PINS[name]
    path = folder / f"{artifact}.zip"
    require(path.is_file() and not path.is_symlink(), f"expected regular file {artifact}.zip")
    with path.open("rb") as stream:
        raw = stream.read(length + 1)
    require(len(raw) == length and sha256(raw).hexdigest() == expected, f"ZIP differs for {artifact}")
    names = {"receipt.json", "commit.txt"} | EXTRA.get(name, set())
    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.namelist()
        require(len(entries) == len(names) + 1 and set(entries) == names | {"SHA256SUMS"},
                f"unexpected contents for {artifact}")
        data = {key: archive.read(key) for key in names}
        sums = archive.read("SHA256SUMS").decode("ascii").splitlines()
        target = sorted(f"{sha256(body).hexdigest()}  {key}" for key, body in data.items())
        require(sorted(sums) == target, f"internal checksums differ for {artifact}")
        require(data["commit.txt"] == (HEAD + "\n").encode(), f"revision differs for {artifact}")
    return data


def compare_source(source, data, browser, outstanding):
    root = source / "research/genesis_test/constitutional_testnet"
    for key, file in (("monetary", "qualification-receipt.json"),
                      ("ipfs", "ipfs-fixture-receipt.json"),
                      ("productive", "productive-fixture-receipt.json")):
        require(data[key]["receipt.json"] == (root / file).read_bytes(), f"{file} differs")
    file = "stack-fixture-receipt.json"
    require(data["monetary"][file] == (root / file).read_bytes(), f"{file} differs")
    module = {k: v for k, v in browser.items() if k != "browser_ui_qualification"}
    require(module == json.loads((root / "browser-fixture-receipt.json").read_bytes()), "browser fixture differs")
    # Literal data only. Do not run code from the candidate.
    import ast
    path = source / "qualification/v888_evidence/inventory.py"
    tree = ast.parse(path.read_bytes())
    groups, = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == "GATES" for t in node.targets)]
    require({f"{group}.{case}" for group in groups for case in groups[group].split()} == set(outstanding),
            "case identifiers differ")


def verify(folder, source=None):
    data = {name: read(folder, name) for name in PINS}
    reports = {name: json.loads(row["receipt.json"]) for name, row in data.items()}
    for key, report in reports.items():
        require(report["source_revision"] == (HEAD if key == "integrated" else STOCK), f"{key} source")
        require(report["financial_activation"] is False, f"{key} scope")
    record = reports["integrated"]
    digest = sha256(data["integrated"]["receipt.json"]).hexdigest()
    gaps = json.loads(data["integrated"]["outstanding.json"])
    require(gaps["lab_receipt_sha256"] == digest and gaps["commit"] == HEAD, "unbound lab receipt")
    require(gaps["accepted_live_cases"] == gaps["live_hours_evidenced"] == 0
            and gaps["authorization"] == "NONE" and gaps["live_qualification"] == "HOLD"
            and len(gaps["outstanding"]) == 29, "evidence scope differs")
    monetary = reports["monetary"]
    require(monetary["allocation_atoms"] == {k: str(v * 10**14) for k, v in ALLOCATIONS.items()}
            and monetary["decimals"] == 9 and monetary["supply_atoms"] == str(10**18)
            and reports["productive"]["conserved_supply_atoms"] == str(10**18), "allocation mismatch")
    trial = record["elapsed_trial"]
    require(len(trial["finality_gaps_ms"]) == trial["height"] and trial["replayed"] is True
            and record["public_launch"] is False and trial["independent_custody"] is False, "trial scope")
    require(record["browser_ui_qualification"] == reports["browser"]["browser_ui_qualification"]
            and record["ipfs_peer_qualification"] == reports["ipfs"]["ipfs_peer_qualification"],
            "component results differ")
    if source is not None:
        compare_source(source, data, reports["browser"], gaps["outstanding"])
    return {"scope": "isolated CI summaries only", "commit": HEAD,
            "verified_zip_count": len(data), "verified_internal_files": sum(map(len, data.values())),
            "compared_source_fixtures_and_case_ids": source is not None, "receipt_sha256": digest,
            "lab_first_transaction_id": trial["first_receipt"], "lab_height": trial["height"],
            "lab_seconds": trial["seconds"], "lab_restarts": trial["restarts"],
            "max_inter_finality_ms": max(trial["finality_gaps_ms"]), "lab_atoms": monetary["supply_atoms"],
            "missing": sorted(gaps["outstanding"]), "accepted_live_cases": 0, "live_hours_evidenced": 0,
            "authorization": "NONE", "live_qualification": "HOLD"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.folder, args.source), indent=2))
    except (OSError, BadZipFile, ValueError, TypeError, SyntaxError, KeyError) as exc:
        parser.exit(1, f"Readback incomplete | {exc}\n")
