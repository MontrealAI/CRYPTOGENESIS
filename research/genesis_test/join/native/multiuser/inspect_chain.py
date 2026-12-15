"""Signer-free JOIN-1 verification of a retained directory of CID-named raw blocks.

Use the original 478a7e3 port.py and unmodified native package on PYTHONPATH.
Supply the trusted bootstrap separately. Never infer the anchor from a provider.
"""
import argparse
import base64
import hashlib
import json
import re
from pathlib import Path

import port
from next_action import coverage

def require(test, message):
    if not test:
        raise ValueError(message)

def raw_cid(raw):
    return "b" + base64.b32encode(bytes([1, 85, 18, 32]) + hashlib.sha256(raw).digest()).decode().rstrip("=").lower()

def verify(directory, root, anchor, txid=None):
    lengths = {}
    def get(cid):
        require(type(cid) is str and re.fullmatch("bafkrei[a-z2-7]{52}", cid), "raw CID required")
        with (directory / cid).open("rb") as stream:
            raw = stream.read(1048577)
        require(0 < len(raw) <= 1048576 and raw_cid(raw) == cid, "incorrect CID or length")
        lengths[cid] = len(raw)
        return raw.decode("utf-8")
    manifest = json.loads(get(root))
    require(manifest["schema"] == "join-native-history-1", "history schema")
    count = len(manifest["seals"])
    require(1 <= count <= 40 and anchor["height"] == 1, "bounded history and commissioned bootstrap required")
    parts = {"profile": get(manifest["profile"])}
    for field in ("seals", "receipts", "checkpoints"):
        require(isinstance(manifest[field], list) and len(manifest[field]) == count, "incomplete history")
        parts[field] = [get(c) for c in manifest[field]]
    data = port.decode_parts(parts)
    require(data["chain"] == anchor["chain"] and data["pin"] == anchor["pin"], "unexpected chain or authority")
    require(port.digest(data["checkpoints"][0]) == anchor["head"], "checkpoint mismatch")
    current, _, rows = port.replay(data, False, recover=True)
    require(rows[0]["receipt"]["block_hash"] == anchor["tip"], "unexpected checkpoint tip")
    genesis = data["genesis"]
    require(genesis["launch_profile"] == "pq-only-valueless-v1" and
            genesis["round_protocol"] == "standard-dual-pq-rounds-v2" and
            genesis["native_asset"]["symbol"] == "TEST", "wrong TEST profile")
    out = dict(root=root, blocks=len(lengths), bytes=sum(lengths.values()), height=current.height,
               tip=current.tip, commitment=current.state_commitment(), grant_count=0, transfers=[],
               capabilities=dict(compute=current.compute_config() is not None, replacement="validator_membership" in genesis,
               expansion=current.validator_roster_limit is not None, governed_profile="valueless_profile_progression" in genesis,
               capability_admission="evolution_registry" in genesis))
    out["native_refusals"] = coverage(current)
    funded = set()
    for i, row in enumerate(rows):
        for j, envelope in enumerate(data["seals"][i]["native_block"]["body"]["transactions"]):
            body = envelope["body"]
            fields = body["payload"]
            if body["kind"] == "sponsor_account":
                require(fields["account"] not in funded, "duplicate grant")
                funded.add(fields["account"])
            elif body["kind"] == "transfer":
                out["transfers"].append(dict(height=i+1, id=row["ids"][j], amount=fields["amount"],
                    fee=fields["fee"], nonce=body["nonce"], signatures=len(row["certificate"]),
                    settlement=row["settlements"][j], receipt=manifest["receipts"][i]))
    out["grant_count"] = len(funded)
    if txid:
        matches = [r for r in out["transfers"] if r["id"] == txid]
        require(len(matches) == 1, "requested transfer absent or repeated")
        require(port.payment_receipt(parts, anchor, txid)["settlement"] == matches[0]["settlement"], "settlement mismatch")
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("raw_directory", type=Path)
    ap.add_argument("manifest_cid")
    ap.add_argument("authenticated_anchor", type=Path)
    ap.add_argument("--transaction")
    args = ap.parse_args()
    print(json.dumps(verify(args.raw_directory, args.manifest_cid, json.loads(args.authenticated_anchor.read_bytes()),
                            args.transaction), indent=2))
