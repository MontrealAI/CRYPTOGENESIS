"""Private TEST only. Prepare one W1 stack, or audit a complete Fulu epoch.

prepare W1_DIR NEW_SIBLING N   Generate pinned launcher and gate in a new sibling
    of W1_DIR. Follow W1 ETHEREUM.md using the generated pair in an isolated
    loopback-only namespace. Never publish the network directory.
capture N EPOCH PRE_GATE POST_GATE OUT   Run within that same namespace. Supply
    valid W1 gate receipts from before the epoch and after finalization of the
    entire following epoch. Keep the public transcript and its SHA-256.
read OUT   Repeat the transcript checks without network or keys.

A common-operator observation. No independent BLS, Casper, SSZ body or clock
proof. The reader trusts both gated endpoints and stored observations. Canonical
inclusions are a lower bound on performance. Missing inclusions need separately
verified validator output to distinguish missed work from unincluded work.
Aggregation duties, signer uptime, settlement proofs and fault trials are
separate requirements. This tool never awards a score or active-identity pass.
"""
import argparse
import hashlib
import http.client
import json
import re
from pathlib import Path

RUNGS = (7, 25, 37, 64, 100)
W1 = {
    "eth_net.py": ("47fb46baee9704de09b335b614e473693749dc9ad61ad2a12129d482b3230ac9",
                   "COUNT = 64"),
    "eth_gate.py": ("62e5b46f7b1ffa74708badc37840cc74124ad7bf9629449f989f0a1d3c6bcf11",
                    "len(active) == 64"),
}
GUARD = """    import socket
    if {name for _, name in socket.if_nameindex()} != {'lo'}:
        raise SystemExit('private loopback-only namespace required')
"""


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(src, dst, n):
    check(n in RUNGS and src.resolve().parent == dst.resolve().parent, "use a W1 sibling")
    outputs = {}
    for name, (digest, literal) in W1.items():
        data = (src / name).read_bytes()
        check(sha(data) == digest, "W1 source mismatch " + name)
        text = data.decode().replace(literal, literal.replace("64", str(n)))
        text = text.replace("def main():\n", "def main():\n" + GUARD)
        compile(text, name, "exec")
        outputs[name] = text.encode()
    dst.mkdir(mode=0o700)
    for name, raw in outputs.items():
        (dst / name).write_bytes(raw)
    return {name: sha(raw) for name, raw in outputs.items()}


def uint(value):
    check(type(value) in (str, int) and re.fullmatch("0|[1-9][0-9]*", str(value)),
          "bad unsigned integer")
    return int(value)


def hexdata(value, width):
    check(re.fullmatch("0x[0-9a-f]{%d}" % (2 * width), value), "bad hex")
    return bytes.fromhex(value[2:])


def bitset(value, length, delimiter=False):
    bits = int.from_bytes(hexdata(value, (length + int(delimiter) + 7) // 8), "little")
    check(bits >> length == int(delimiter), "invalid SSZ bit length")
    return [j for j in range(length) if bits & (1 << j)]


def beacon_header_root(b):
    # SSZ hash_tree_root(BeaconBlockHeader). Body root remains a trusted
    # endpoint input, because only the fields needed here are exported.
    leaves = [uint(b[k]).to_bytes(32, "little") for k in ("slot", "proposer")]
    leaves.extend(hexdata(b[k], 32) for k in ("parent", "beacon_state", "body"))
    leaves.extend([bytes(32)] * 3)
    while len(leaves) > 1:
        leaves = [hashlib.sha256(l + r).digest() for l, r in zip(leaves[::2], leaves[1::2])]
    return "0x" + leaves[0].hex()


def gates(pre, post, n, epoch):
    check(n in RUNGS and epoch > 0, "unsupported window")
    ident = pre["identity"]
    check(ident == post["identity"] and ident["network"] == 184184 and
          ident["peers"] == 0 and ident["active"] == n, "wrong chain or roster")
    a, b = pre["checkpoint"], post["checkpoint"]
    check(0 < uint(a["epoch"]) < epoch and uint(a["head_slot"]) < 32 * epoch
          and uint(b["epoch"]) >= epoch + 2 and uint(b["slot"]) >= 32 * (epoch + 2) - 1
          and uint(b["height"]) > uint(a["height"]) > 0
          and uint(b["head_slot"]) > uint(a["head_slot"]), "incomplete gate coverage")
    for item in (a, b):
        for field in ("root", "execution_hash", "state_root", "receipts_root"):
            check(any(hexdata(item[field], 32)), "zero commitment")
    check(a["root"] != b["root"] and a["execution_hash"] != b["execution_hash"],
          "no checkpoint progress")


def collect(n, epoch, pre, post):
    import socket
    check({name for _, name in socket.if_nameindex()} == {"lo"}, "loopback only")
    gates(pre, post, n, epoch)

    def get(path):
        c = http.client.HTTPConnection("127.0.0.1", 15052, timeout=10)
        try:
            c.request("GET", "/eth/" + path, headers={"Accept": "application/json"})
            r = c.getresponse()
            check(r.status == 200, "beacon API unavailable " + path)
            return json.loads(r.read())
        finally:
            c.close()

    def finalized(path):
        reply = get(path)
        check(reply["finalized"] is True and reply["execution_optimistic"] is False,
              "unsafe " + path)
        return reply["data"]

    check(get("v1/beacon/genesis")["data"] == pre["identity"]["genesis"], "wrong genesis")
    start = 32 * epoch
    base = f"v1/beacon/states/{start}/"
    roster = finalized(base + "validators")
    committees = finalized(base + "committees")
    sync = finalized(base + "sync_committees")["validators"]
    proposers = get(f"v1/validator/duties/proposer/{epoch}")
    check(proposers["execution_optimistic"] is False, "optimistic duty schedule")
    blocks = []
    root = post["checkpoint"]["root"]
    for _ in range(uint(post["checkpoint"]["slot"]) - uint(pre["checkpoint"]["slot"]) + 1):
        header = finalized("v1/beacon/headers/" + root)
        check(header["root"] == root and header["canonical"] is True, "forked header")
        h = header["header"]["message"]
        slot = uint(h["slot"])
        block = get("v2/beacon/blocks/" + root)
        check(block["version"].lower() == "fulu" and block["finalized"] is True
              and block["execution_optimistic"] is False, "unsafe block")
        msg = block["data"]["message"]
        check(all(h[k] == msg[k] for k in ("slot", "proposer_index", "parent_root", "state_root")),
              "header mismatch")
        body = msg["body"]
        payload = body["execution_payload"]
        blocks.append(dict(root=root, parent=h["parent_root"], slot=slot,
                           beacon_state=h["state_root"], body=h["body_root"],
                           proposer=uint(h["proposer_index"]), execution=payload["block_hash"],
                           previous=payload["parent_hash"], height=uint(payload["block_number"]),
                           state=payload["state_root"], receipts=payload["receipts_root"],
                           attestations=body["attestations"],
                           sync=body["sync_aggregate"]["sync_committee_bits"]))
        if slot <= uint(pre["checkpoint"]["slot"]):
            break
        root = h["parent_root"]
    return dict(n=n, epoch=epoch, pre=pre, post=post, roster=roster,
                committees=committees, sync=sync, proposers=proposers["data"],
                dependent_root=proposers["dependent_root"], blocks=blocks)


def audit(record):
    n, e = uint(record["n"]), uint(record["epoch"])
    gates(record["pre"], record["post"], n, e)
    start, end = e * 32, (e + 1) * 32
    roster = {}
    for row in record["roster"]:
        i, v = uint(row["index"]), row["validator"]
        check(i not in roster and row["status"] == "active_ongoing" and v["slashed"] is False
              and uint(v["effective_balance"]) == 32000000000, "invalid roster or voting power")
        check(any(hexdata(v["pubkey"], 48)), "zero pubkey")
        roster[i] = v["pubkey"]
    ids = set(range(n))
    check(set(roster) == ids and len(set(roster.values())) == n, "roster cardinality")
    # W1 deposits in listed order, using fixed withdrawal destination and balance.
    public = "".join(roster[i][2:] + ":01" + "00"*11 + "ab"*20 + ":32000000000\n"
                     for i in range(n))
    check(sha(public.encode()) == record["pre"]["identity"]["pins"]["files"]["validators.txt"],
          "validator commitment")
    committees, proposers = {}, {}
    for row in record["committees"]:
        slot = uint(row["slot"])
        check(slot not in committees and start <= slot < end and uint(row["index"]) == 0,
              "invalid committee")
        committees[slot] = list(map(uint, row["validators"]))
    for s in range(start, end):
        expected = (s-start+1)*n//32 - (s-start)*n//32
        check(len(committees.setdefault(s, [])) == expected, "committee size or omission")
    check(sorted(i for c in committees.values() for i in c) == list(range(n)), "attester roster")
    for row in record["proposers"]:
        slot, i = uint(row["slot"]), uint(row["validator_index"])
        check(slot not in proposers and start <= slot < end and i in ids and
              row["pubkey"] == roster[i], "invalid proposal duty")
        proposers[slot] = i
    check(len(proposers) == 32, "incomplete proposer schedule")
    sync = list(map(uint, record["sync"]))
    check(len(sync) == 512 and set(sync) <= ids, "invalid sync roster")
    # A sync message in slot s is included in block s+1. At the period
    # transition it uses the next committee. Reject ambiguous windows.
    check(e % 256 != 255, "sync period crossing requires next committee evidence")
    assigned = {
        "attest": {(s, i) for s, members in committees.items() for i in members},
        "propose": set(proposers.items()),
        "sync": {(s, i) for s in range(start, end) for i in set(sync)},
    }
    seen = {k: set() for k in assigned}
    slots, roots = {}, set()
    blocks = record["blocks"]
    check(len(blocks) >= 2 and blocks[-1]["slot"] < start, "short chain")
    for pos, b in enumerate(blocks):
        s = uint(b["slot"])
        check(b["root"] not in roots and s not in slots, "duplicate block")
        for key in ("root", "execution", "state", "receipts", "parent", "previous"):
            check(any(hexdata(b[key], 32)), "zero hash")
        check(beacon_header_root(b) == b["root"], "wrong header hash")
        if pos in (0, len(blocks)-1):
            cp = record["pre" if pos else "post"]["checkpoint"]
            check((s, b["root"], b["height"], b["execution"], b["state"], b["receipts"]) ==
                  tuple(cp[k] for k in ("slot", "root", "height", "execution_hash", "state_root",
                                        "receipts_root")), "unanchored tip")
        if pos:
            child = blocks[pos-1]
            check(s < child["slot"] and b["root"] == child["parent"]
                  and b["execution"] == child["previous"] and b["height"]+1 == child["height"],
                  "broken parent chain")
        roots.add(b["root"])
        slots[s] = b
        if start <= s < end:
            check(uint(b["proposer"]) == proposers[s], "wrong proposer")
            seen["propose"].add((s, proposers[s]))
        if start < s <= end:
            for j in bitset(b["sync"], 512):
                seen["sync"].add((s-1, sync[j]))
        for att in b["attestations"]:
            a = uint(att["data"]["slot"])
            if not start <= a < end:
                continue
            check(a < s < end + 32 and uint(att["data"]["target"]["epoch"]) == e and
                  uint(att["data"]["index"]) == 0 and bitset(att["committee_bits"], 64) == [0],
                  "wrong attestation window or committee")
            indices = bitset(att["aggregation_bits"], len(committees[a]), True)
            check(indices, "empty included aggregate")
            for j in indices:
                seen["attest"].add((a, committees[a][j]))
    check(slots[max(s for s in slots if s < start)]["root"] == record["dependent_root"],
          "wrong proposer schedule root")
    result = {}
    for role, duties in assigned.items():
        check(seen[role] <= duties, "unassigned duty")
        missing = sorted(duties - seen[role])
        result[role] = dict(assigned=len(duties), included=len(seen[role]),
                            performed_lower_bound=len(seen[role]), missed_upper_bound=len(missing),
                            performed=None if missing else len(duties),
                            missed=None if missing else 0, unresolved=missing,
                            included_identities=sorted({i for _, i in seen[role]}))
    return dict(n=n, epoch=e, duties=result, score_eligible=False,
                empty_attester_slots=sum(not members for members in committees.values()),
                basis="Gated CL/EL observation only. See module limits.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="action", required=True)
    q = sub.add_parser("prepare")
    q.add_argument("w1", type=Path)
    q.add_argument("out", type=Path)
    q.add_argument("n", type=int, choices=RUNGS)
    q = sub.add_parser("capture")
    q.add_argument("n", type=int, choices=RUNGS)
    q.add_argument("epoch", type=int)
    for key in ("pre", "post", "out"):
        q.add_argument(key, type=Path)
    sub.add_parser("read").add_argument("record", type=Path)
    args = p.parse_args()
    if args.action == "prepare":
        result = prepare(args.w1, args.out, args.n)
    else:
        if args.action == "capture":
            record = collect(args.n, args.epoch, json.loads(args.pre.read_bytes()),
                             json.loads(args.post.read_bytes()))
            with args.out.open("x") as out:
                json.dump(record, out, sort_keys=True)
            path = args.out
        else:
            path = args.record
        raw = path.read_bytes()
        result = audit(json.loads(raw))
        result["sha256"] = sha(raw)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
