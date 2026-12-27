"""Check a private H4-Owner-Proof.zip against independently retained pins.

Run inside the authenticated TEST runtime. Never prints account or host data.
No signing, network, wallet recovery, store access or authorization.
"""
import hashlib
import json
import time
import zipfile
from pathlib import Path

ISSUANCE_PROOF = "8a1814d3480d209f976dd75a949d8a828d997b1344b248f84cd3a3eb8caa2b83"
THIRD_SEAL = "bce3efd4603935d27c271e24b4e121744cd34c5a3dea462e33a97fe87d8e378f"
GENESIS = "91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70"
GRANT = "cfdf602cada0f399b4987cda38803fc2adca351f2532d4bf6bdd2d104f3966dc"
H2 = "4574b6d480538fbf0c32ac081fafd19ca4863600a737bb69097464de3b7e621c1e91e6bc8421cd56147b456888ddbfef:d450b50634d8447d70f2ad718d810b8d3ffc6106fd0154c322e7675e0b75cebaa887fd5506a93419829245b7a58fcb52"
H3 = "0acc258fcc7daeba04d5abf8123a2985b11ce5d96953ca921133e31ec63da4985deb10f07072e9a3581e7ce24eef2871:35fb72f310860d449c954e5bf7e354dacd5ef105a59579ecc0e09c31aa313f963fd4487f5c34ce3282bfe28cab21a2fe"
NAMES = {"public-profile.json", "retained-witnessed-3.json", "proof-pins.json",
         "retained-pin.txt", "seal-1.json", "seal-2.json", "seal-3.json"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition):
    if not condition:
        raise ValueError("HOLD: unexpected historical proof material")


def read_archive(path, expected):
    import io
    with Path(path).open("rb") as f:
        data = f.read((16 << 20) + 1)
    require(len(data) <= 16 << 20 and digest(data) == expected)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(len(z.infolist()) == len(NAMES) and set(z.namelist()) == NAMES)
        require(all(0 < i.file_size <= 3 << 20 for i in z.infolist()))
        return {k: z.read(k) for k in NAMES}


def check(path, expected, backend):
    from cryptogenesis import history
    from cryptogenesis.codec import canonical
    from h3_payment_readback import certified_funded_floor

    files = read_archive(path, expected)
    proof = files["retained-witnessed-3.json"]
    seals = [files[f"seal-{i}.json"] for i in (1, 2, 3)]
    profile = files["public-profile.json"]
    require(digest(proof) == ISSUANCE_PROOF and digest(seals[2]) == THIRD_SEAL)
    pins = dict(profile=digest(profile), seals=list(map(digest, seals)),
                genesis=GENESIS, h2_tip=H2, h3_tip=H3, grant=GRANT,
                owner_proof=ISSUANCE_PROOF)
    require(files["proof-pins.json"] == canonical(pins))
    funded = certified_funded_floor(profile, seals, proof, pins, backend)
    cp = funded["retained"]
    require(files["retained-pin.txt"] == digest(canonical(cp)).encode())
    policy = funded["profile"]
    now = int(time.time())
    result = dict(historical=True, height=3, grant=100, supply=10000,
                  current=False, activation=False, renewal=False)
    if now >= cp["statement"]["valid_until"]:
        return dict(result, reason="expired")
    history.authenticate(policy["policy"], policy["pin"], cp, at_unix=now,
                         minimum_height=3, backend=backend)
    return dict(result, current=True)


if __name__ == "__main__":
    import sys
    from cryptogenesis.crypto import OpenSSLCrypto
    if len(sys.argv) != 3:
        raise SystemExit("Expected private proof ZIP and independently obtained SHA-256")
    print(json.dumps(check(sys.argv[1], sys.argv[2], OpenSSLCrypto()), sort_keys=True))
