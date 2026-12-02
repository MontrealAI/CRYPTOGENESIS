"""Verify the preserved public receipts and, optionally, a directory of downloaded release assets."""

from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SOURCE = "c8598d6683864f4c3359b02fa5f0cf04dd9d434a"
MANIFEST = "b430b0a95a55d727be284d38f63ab13d29b2231a8c0efe8e8026d8720f628e4e"
OS = {"Linux": ("Linux", "x86_64"), "macOS": ("Darwin", "arm64"), "Windows": ("Windows", "AMD64")}
GROUPS = {"asset_ownership_and_revocation", "asset_sale_and_reversion", "commercial", "evolution",
          "licensed_instrument_execution", "monetary", "productive"}


def require(condition, problem):
    if not condition:
        raise ValueError(problem)


def verify_file(path, expected):
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == expected, f"digest mismatch for {path.name}")


def verify(directory=None):
    r = json.loads((HERE/"register.json").read_text(encoding="utf-8"))
    require((r["source_commit"], r["release_id"], r["asset_count"]) == (SOURCE, 466809596, 23), "release identity")
    expected = {name: v["sha256"] for name, v in r["release_files"].items()}
    require(expected["SHA256SUMS"] == MANIFEST, "release manifest pin")
    for name, sha in expected.items():
        verify_file(HERE/name, sha)
    for line in (HERE/"SHA256SUMS").read_text(encoding="ascii").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9_.-]+)", line)
        require(match and match[2] not in expected, "invalid or repeated manifest entry")
        expected[match[2]] = match[1]
    require(len(expected) == 23 and set(OS) == set(r["consumer_artifacts"]), "package or platform missing")
    if directory:
        for name, sha in expected.items():
            verify_file(directory/name, sha)
        require(sum((directory/name).stat().st_size for name in expected) == r["asset_bytes"], "release size")
    reports, checkpoint = [], None
    for platform, entry in sorted(r["consumer_artifacts"].items()):
        path = HERE/entry["file"]
        require(path.parent == HERE and path.stat().st_size == entry["size"], "receipt name or size")
        verify_file(path, entry["sha256"])
        with ZipFile(path) as archive:
            def read(name):
                return json.loads(archive.read(name))
            acquisition = read("downloads.json")
            require((acquisition["runner_os"], acquisition["source_commit"], acquisition["release_id"],
                     acquisition["release_url"]) == (platform, SOURCE, r["release_id"], r["release_url"]),
                    "package acquisition source")
            require(acquisition["immutable"] is True and acquisition["attestation_verified"] is True
                    and acquisition["manifest_entries"] == 21, "package manifest or attestation")
            files = acquisition["downloaded"]
            require(all(value == "sha256:" + expected[name] for name, value in files.items()), "download checksum")
            require(len(files) == (23 if platform == "Linux" else 6), "download count")
            anchor = read("historical-checkpoint.json")
            require(anchor["height"] == 2 and (checkpoint is None or anchor == checkpoint), "historical checkpoint")
            checkpoint = anchor
            clients = read("wallet-verification.json")
            require(clients["source"] == SOURCE and (clients["system"], clients["machine"]) == OS[platform],
                    "installed platform or source")
            native = clients["native_clients"]
            kinds = {"wheel", "linux_amd64_elf"} if platform == "Linux" else {"wheel"}
            require(set(native) == kinds and all((v["height"], v["tip"]) == (2, anchor["tip"]) for v in native.values()),
                    "installed clients did not replay the historical tip")
            wallet = clients["wallet"]
            events = {wallet[v] for v in ("funded", "transferred", "rotated", "recovered")}
            require(wallet["height"] == 6 and len(events) == 4 and all(re.fullmatch(r"[0-9a-f]{64}", v) for v in events),
                    "wallet funding, transfer, rotation or recovery")
            if platform == "Linux":
                producer = read("independent-producers.json")
                portable = read("portable-verification.json")
                require(producer["source_commit"] == SOURCE and producer["reproduced_source_tar_and_operator_zip"] is True
                        and producer["verified_oci_layers"] == 8, "producer comparison")
                require(portable["source"] == SOURCE and portable["financial_authority"] is False
                        and set(portable["verified"]) == GROUPS, "portable evidence groups")
                require(all(expected[k] == v for k, v in portable["release_asset_sha256"].items()), "replay sources")
            reports.append({"platform": platform, "downloads": len(files), "clients": sorted(native), "wallet_height": 6})
    return {"release_id": r["release_id"], "source_commit": SOURCE, "manifest_sha256": MANIFEST,
            "local_assets_checked": len(expected) if directory else 0, "consumer_receipts": reports}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, help="optional directory containing all 23 public release assets")
    args = parser.parse_args()
    print(json.dumps(verify(args.assets), indent=2))
