"""Public Merkle-sum roster and bounded native Prague calldata for a funded procurement round."""
from dataclasses import dataclass
from hashlib import sha256
import argparse
import json
from pathlib import Path

DEPTH = 13
CAPACITY = 2**DEPTH
MAX_AMOUNT = 2**64 - 1
SOURCE = Path(__file__).with_name("prague")
REVIEW = "review(uint32,address,bytes32,uint64,bytes32,bytes32[13],uint64[13])"


def u64(n):
    if type(n) is not int or not 0 <= n <= MAX_AMOUNT:
        raise ValueError("amount outside uint64")
    return n.to_bytes(8, "big")


def typed_hex(value, size):
    if not isinstance(value, str) or len(value) != size*2 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("expected fixed-width lowercase hexadecimal")
    return bytes.fromhex(value)


@dataclass(frozen=True)
class Commission:
    payee: str
    spec: str
    amount: int

    def leaf(self, index):
        a, s = native_role(self.payee), typed_hex(self.spec, 32)
        if not any(a) or not any(s) or self.amount == 0:
            raise ValueError("each commission requires a payee, specification and positive amount")
        return sha256(b"\0" + index.to_bytes(4,"big") + a + s + u64(self.amount)).digest(), self.amount


def combine(left, right):
    lh, ls = left
    rh, rs = right
    u64(ls + rs)
    return sha256(b"\x01" + lh + u64(ls) + rh + u64(rs)).digest(), ls + rs


class Manifest:
    def __init__(self, commissions):
        if not 0 < len(commissions) <= CAPACITY or len({c.spec for c in commissions}) != len(commissions):
            raise ValueError("provide one distinct prospective specification per funded entry")
        self.commissions = tuple(commissions)
        rows = [item.leaf(i) for i, item in enumerate(self.commissions)]
        rows.extend((sha256(b"\x02" + i.to_bytes(4,"big")).digest(), 0) for i in range(len(rows), CAPACITY))
        self.layers = [rows]
        while len(rows) > 1:
            rows = [combine(rows[i], rows[i+1]) for i in range(0, len(rows), 2)]
            self.layers.append(rows)
        self.root = rows[0]

    def proof(self, index):
        if type(index) is not int or not 0 <= index < len(self.commissions):
            raise ValueError("commission outside roster")
        return [layer[(index >> level) ^ 1] for level, layer in enumerate(self.layers[:-1])]


def verify(root, count, index, commission, proof):
    if not 0 <= index < count <= CAPACITY or len(proof) != DEPTH:
        return False
    node = commission.leaf(index)
    for i, sibling in enumerate(proof):
        node = combine(sibling, node) if ((index >> i) & 1) else combine(node, sibling)
    return node == root


def contract():
    data = json.loads((SOURCE / "commission-pool.json").read_text())
    if sha256((SOURCE / "CommissionPool.sol").read_bytes()).hexdigest() != data["source_sha256"]:
        raise ValueError("compiled pool source commitment differs")
    return data["artifacts"]["CommissionPool"]


def words(*args):
    return "".join(x.to_bytes(32, "big").hex() if type(x) is int else x.hex().rjust(64,"0") for x in args)


def native_role(address):
    from sovereign_compute.evm import ADDRESS_PREFIX
    value = typed_hex(address, 20)
    if not value.startswith(ADDRESS_PREFIX) or not any(value[-8:]):
        raise ValueError("choose a native principal from the authenticated account registry")
    return value


def creation(manifest, expiry, sponsor, first, second):
    principals = {native_role(addr) for addr in (sponsor,first,second)}
    if len(principals)!=3 or any(native_role(c.payee) in principals for c in manifest.commissions):
        raise ValueError("enroll separate sponsor, reviewers and beneficiaries")
    if type(expiry) is not int or not 0 < expiry <= MAX_AMOUNT:
        raise ValueError("provide the certified expiry height")
    root_hash, total = manifest.root
    return contract()["create"] + words(root_hash, total, len(manifest.commissions), expiry,
                                         typed_hex(first, 20), typed_hex(second, 20))


def review_call(index, item, evidence, proof):
    if type(index) is not int or not 0 <= index < CAPACITY or len(proof) != DEPTH:
        raise ValueError("incorrect proof index or depth")
    if not any(typed_hex(evidence,32)):
        raise ValueError("supply the accepted evidence digest")
    return contract()["selectors"][REVIEW] + words(index, typed_hex(item.payee,20), typed_hex(item.spec,32),
        item.amount, typed_hex(evidence,32), *(h for h,_ in proof), *(s for _,s in proof))


def read_manifest(path):
    entries = []
    fingerprint = sha256()
    with path.open("rb") as stream:
        while line := stream.readline(513):
            if len(line)>512 or len(entries)>=CAPACITY:
                raise ValueError("manifest exceeds the published per-pool budget")
            fingerprint.update(line)
            row = json.loads(line)
            if not isinstance(row,dict) or set(row)!={"payee","spec","amount"}:
                raise ValueError("use payee, spec and amount per JSON line")
            entries.append(Commission(**row))
    return Manifest(entries), fingerprint.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path,help="ordered public roster, one JSON object per line")
    commands = parser.add_subparsers(dest="command",required=True)
    commands.add_parser("inspect")
    deploy = commands.add_parser("fund")
    for role in ("sponsor","first","second"):
        deploy.add_argument("--"+role,required=True,help="authenticated native EVM alias")
    deploy.add_argument("--expiry",type=int,required=True)
    review = commands.add_parser("review")
    review.add_argument("--index",type=int,required=True)
    review.add_argument("--evidence",required=True)
    review.add_argument("--to",required=True,help="deployed pool address at your certified checkpoint")
    args = parser.parse_args()
    tree, roster_digest = read_manifest(args.manifest)
    output = {"count":len(tree.commissions),"root":tree.root[0].hex(),"amount":tree.root[1],
              "manifest_sha256":roster_digest}
    if args.command=="fund":
        data = creation(tree,args.expiry,args.sponsor,args.first,args.second)
        output["unsigned"] = {"action":"evm_create","input":{"data":data,"value":tree.root[1],"gas":800000}}
    elif args.command=="review":
        from sovereign_compute.evm import code_commitment
        typed_hex(args.to,20)
        proof = tree.proof(args.index)
        data = review_call(args.index,tree.commissions[args.index],args.evidence,proof)
        output["unsigned"] = {"action":"evm_call","input":{"to":args.to,"data":data,"value":0,"gas":110000,
                              "code":code_commitment(contract()["runtime"])}}
    print(json.dumps(output,indent=2))


if __name__=="__main__":
    main()
