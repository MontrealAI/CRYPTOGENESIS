"""Check for a certificate exactly one beyond the collected prefix. Does not grant a campaign pass."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from cryptogenesis import codec, wallet
from qualification import proof_components as proofs
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger
if __name__ == "__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
from failed_subsets import FOLDER, readback, require


def diagnose(archive, expected):
    parent = StandardNativeLedger(wallet.read_json(archive / "genesis.json"))
    require(parent.committee_test and parent.genesis["native_asset"]["symbol"] == "TEST")
    with (archive / "local-runtime-samples.jsonl").open("rb") as f:
        for line in f:
            row = json.loads(line)
            seal = proofs.load(archive/"seals"/f"{parent.height+1:08}", "seal", proofs.anchor(parent))["seal"]
            parent = verify_certified(parent, seal)
            require(parent.tip == row["tip"] and parent.height == row["height"])
    require(parent.height > 0 and not (archive / "report.json").exists())
    evidence = readback(archive, expected)
    result = dict(prefix=parent.height, parent=parent.tip, credit=False, next_verified=0,
                  status="unknown", missing=evidence["missing"])
    if evidence["missing"]:
        return result
    root = archive / FOLDER
    manifest = json.loads((root / "manifest.json").read_bytes())
    index = {}
    offset = 0
    for key, length in manifest["objects"]:
        index[key] = (offset, length)
        offset += length

    def lookup(key):
        start, length = index[key]
        chunks = bytearray()
        while len(chunks) < length:
            part, pos = divmod(start + len(chunks), manifest["target_bytes"])
            with (root / f"{part:06}.bin").open("rb") as fp:
                fp.seek(pos)
                chunk = fp.read(min(length - len(chunks), manifest["target_bytes"]-pos))
            require(chunk)
            chunks.extend(chunk)
        require(sha256(chunks).hexdigest() == key.split("/")[-1])
        return bytes(chunks)

    def expand(contents):
        return b"".join(lookup(contents[i:i+32].hex()) for i in range(0,len(contents),32))

    links = {}
    for key in index:
        if key.startswith("page-index/"):
            page = expand(lookup(key))
            links[sha256(page).hexdigest()] = key

    def page(key, limit):
        data = expand(lookup(links[key])) if key in links else lookup(key)
        require(len(data) == limit)
        return data

    anchor = proofs.anchor(parent)
    tips = set()
    for key in index:
        if not key.startswith("manifest/"):
            continue
        raw = lookup(key)
        require(raw.endswith(b"\n"))
        if codec.loads(raw[:-1])["anchor"]["height"] != anchor["height"]:
            continue
        candidate = proofs.reconstruct(raw[:-1], page, "seal", anchor)
        tips.add(verify_certified(parent, candidate["seal"]).tip)
        result["next_verified"] += 1
    require(len(tips) <= 1)
    if tips:
        result.update(status="certificate-observed", tip=tips.pop())
    return result


if __name__ == "__main__":
    print(json.dumps(diagnose(Path(sys.argv[1]), sys.argv[2]), sort_keys=True))
