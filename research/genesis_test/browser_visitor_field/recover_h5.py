"""Read-only Community 00001 historical proof recovery. Never signs or starts a node."""
import base64, hashlib, io, json, sys, tarfile
from pathlib import Path

ARCHIVE = "33966e1c51fc96cabf6ee652e569b4d40635ff90909d5002c209f0cd1bb56865"
MANIFEST = "dbf8d8b7b1e4d7f454f8926ff87b76230983faa3514aef60c6a9ed39567b381e"
IDS = {
    3: "cfdf602cada0f399b4987cda38803fc2adca351f2532d4bf6bdd2d104f3966dc",
    4: "643b4b06e2bbd96215469c25bd2a01f82216ce6021ce7186365717ca57bdb252",
    5: "994b04aca886f9d2a64db8318e01c3d942652792fc569e63edd9ad742a2e6390",
}

def require(ok):
    if not ok:
        raise ValueError("H5 proof mismatch")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def recover(path):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size < 8 << 20)
    raw = path.read_bytes()
    require(sha(raw) == ARCHIVE)
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for item in archive:
            if item.isdir() and item.name == "objects":
                continue
            require(item.isfile() and item.name not in files)
            files[item.name] = archive.extractfile(item).read()
    manifest = files.pop("SHA256SUMS")
    require(sha(manifest) == MANIFEST)
    rows = [line.split("  ") for line in manifest.decode().splitlines()]
    require(len(files) == len(rows) and {n: sha(b) for n,b in files.items()} == {n:h for h,n in rows})
    for name, data in files.items():
        if name.startswith("objects/"):
            cid = base64.b32encode(bytes.fromhex("01551220"+sha(data))).decode().lower().rstrip("=")
            require(name == "objects/b"+cid)
    get = lambda cid: json.loads(files["objects/"+cid])
    entry, = json.loads(files["feed.json"])["entries"]
    require(entry["height"] == 5 and entry["ids"] == [IDS[5]])
    cid = entry["cid"]
    chain = []
    for height in range(5,0,-1):
        part = get(cid)
        require(part["height"] == height and part["schema"] == "node-native-chunk-1")
        profile, seal, cp = (get(part[k]) for k in ("profile","seals","checkpoints"))
        block = seal["native_block"]
        require(block["body"]["height"] == height and len(block["certificate"]) == 3)
        require(cp["statement"]["height"] == height and profile["chain"] == entry["chain"])
        require(cp["statement"]["block_id"] == (chain[-1][0]["native_block"]["body"]["parent_hash"] if chain else entry["tip"]))
        chain.append((seal,cp))
        cid = part["previous"]
    require(not cid)
    return profile, chain[::-1]

def replay(profile, chain):
    from cryptogenesis.crypto import OpenSSLCrypto
    from cryptogenesis import history
    from cryptogenesis.submission import transaction_id
    from qualification.unified_rules import StandardNativeLedger
    from qualification.unified_network import verify_certified
    backend = OpenSSLCrypto()
    head = StandardNativeLedger(profile["genesis"], backend)
    policy = profile["policy"]
    history.require_dual_family_witnesses(policy)
    require(policy["witness_threshold"] == 2 and len(policy["witnesses"]) == 3)
    prior = None
    for height,(seal,cp) in enumerate(chain,1):
        head = verify_certified(head,seal)
        anchor,keys = history.authenticate(policy,profile["pin"],cp,backend=backend,
            minimum_height=height,previous=prior,at_unix=cp["statement"]["issued_at"])
        require(head.height == height and head.tip == anchor["block_id"] and
                head.state_commitment() == anchor["state_root"] and head.chain_id == profile["chain"])
        block = seal["native_block"]
        history._observes_history(keys,anchor)(head,block)
        prior = anchor
        accounts = head.state["accounts"]
        require(sum(a["balance"] for a in accounts.values()) == 10000)
        if height >= 3:
            tx, = block["body"]["transactions"]
            require(transaction_id(tx) == IDS[height])
            if height == 3:
                old = tx["body"]["payload"]["account"]
            require(accounts[old]["balance"] == 100 and accounts[old]["nonce"] == 0)
            if height == 4:
                new = tx["body"]["payload"]["account"]
                require(new != old and accounts[new]["balance"] == 100)
                alice = accounts["alice"]["balance"]
            if height == 5:
                require(accounts[new]["balance"] == 84 and accounts["alice"]["balance"] == alice+7)
    print("H5 NATIVE HISTORY VERIFIED | supply 10000 | original 100 | new 84 | alice +7")

if __name__ == "__main__":
    require(len(sys.argv) == 3 and sys.argv[1] in ("--archive","--native"))
    profile,chain = recover(Path(sys.argv[2]))
    print("H5 ARCHIVE INTEGRITY PASS | five linked blocks | no live authority")
    if sys.argv[1] == "--native":
        replay(profile,chain)
