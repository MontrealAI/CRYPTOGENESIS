"""Verify one pinned private TEST history, offline, without signing."""
import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from cryptogenesis import archive, browser_access, codec, crypto, history, submission, wallet_network
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger


def deny(*args, **kwargs):
    raise RuntimeError("replay has no signer")


def require(test, label):
    if not test:
        raise ValueError(label)


def verify(data, pin, tx, catchup=False, after=None):
    # The caller supplies an external profile trust root and payment identifier.
    profile = codec.loads(data["profile.json"])
    require(wallet_network.inspect_profile(profile, pin) == "research", "profile")
    policy = profile["witness_policy"]
    anchors = []
    count = 7 if after else 6 if catchup else 5
    for h in (range(1, count+1) if after or catchup else (1, 4, 5)):
        bundle = codec.loads(data[f"{h}.json"])
        anchor, witnesses = history.authenticate(policy, profile["witness_pin"], bundle,
            at_unix=bundle["statement"]["issued_at"], previous=anchors[-1] if anchors else None)
        require(anchor["height"] == h, "wrong checkpoint")
        anchors.append(anchor)
    if catchup or after:
        deployment = codec.loads(data["deployment.json"])
        require(deployment["schema"] == "private-test-1" and deployment["profile_pin"] == pin and
                deployment["chain_id"] == profile["chain_id"] and deployment["first_block"] == anchors[0]["block_id"]
                and deployment["checkpoint"] == hashlib.sha256(data["1.json"]).hexdigest(), "deployment binding")
    if after:
        require(deployment["source"] == "f1451c5747db481977bc0b1bf2aac89130108ad7" and
                deployment["wheel"] == "ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff" and
                deployment["assets"]["app.js"] == "71dff94019453fa4b383821e88b7f8b483b8ae8c312879f8a1dc438c13589be6" and
                deployment["service"] == "5cadff61f602bdee3c72ddb1b5fa8cf180c2c20aa58d12b09480b1d2f0b28b99",
                "unexpected seat-change build")
    if catchup:
        require(anchors[3]["issued_at"] == anchors[4]["issued_at"], "separate checkpoint batches")
        renewed = codec.loads(data["simulated-renewal.json"])
        issued = renewed["statement"]["issued_at"]
        current, _ = history.authenticate(policy, profile["witness_pin"], renewed, at_unix=issued,
                                          previous=anchors[-1])
        require(issued > bundle["statement"]["valid_until"] and current["height"] == 6,
                "not a same-tip renewal across expiry")
    observe = history._observes_history(witnesses, *anchors)
    blocks, snapshots, ids, rosters = [], [], [], []

    def visit(chain, block):
        observe(chain, block)
        require(browser_access.test_network(chain), "TEST only")
        rosters.append(chain.state["validators"])
        snapshots.append({a: (v["balance"], v["nonce"]) for a, v in chain.state["accounts"].items()})
        require(sum(b for b, _ in snapshots[-1].values()) == 10000, "supply")
        if block is not None:
            items = block["body"]["transactions"]
            require(len(items) == 1, "unexpected batch")
            ids.append(submission.transaction_id(items[0]))
            blocks.append(block)

    with TemporaryDirectory() as d:
        path = Path(d) / "history.jsonl"
        path.write_bytes(data["history.jsonl"])
        chain = archive.verify_archive(path, expected_chain_id=profile["chain_id"],
            expected_tip=anchors[-1]["block_id"], observe_state=visit,
            ledger_type=StandardNativeLedger, crypto=StandardCrypto())
    require(chain.height == count and ids[3] == tx and len(set(ids)) == count, "history or payment ID")

    def receipt(name, height, expected):
        block = blocks[height-1]
        require(ids[height-1] == expected and codec.loads(data[name]) == {
            "certificate": block["certificate"],
            "packet": {"checkpoint": codec.loads(data[f"{height}.json"]), "id": expected,
                       "blocks": [block["body"]], "schema": submission.SETTLEMENT_SCHEMA}},
            "receipt differs from certified payment")

    receipt("before.json" if after else "receipt.json", 4, tx)
    bodies = [b["body"]["transactions"][0]["body"] for b in blocks]
    if after:
        receipt("after.json", 6, after)
        handover = blocks[4]["body"]["transactions"][0]
        change = handover["body"]
        old, new = "validator-3", "validator-4"
        require(change["kind"] == "replace_validator" and change["actor"] == "governance" and
                change["payload"]["outgoing"] == old and change["payload"]["incoming"] == new and
                len(handover["approvals"]) == 3 and len(handover["proof"]) == 2, "governed change")
        prior = profile["genesis"]["validators"]
        active = dict(prior)
        del active[old]
        active[new] = change["payload"]["policy"]
        require(len(prior) == len(active) == 4 and rosters == [prior]*5 + [active]*3 and
                chain.state["retired_validators"] == [old] and snapshots[4] == snapshots[5], "seat continuity")
        for h, block in enumerate(blocks, 1):
            require(block["body"]["epoch"] == int(h > 5) and
                    set(block["certificate"]) <= rosters[h-1].keys(), "wrong authority")
        require(all(old in blocks[h-1]["certificate"] for h in (4, 5))
                and new in blocks[5]["certificate"], "missing duty")
        # Timeline is h4 payment, h5 seat change, h6 return, h7 continuation.
        print("h5", anchors[4]["block_id"], old, "->", new, "after", after)
    first, grant_a, grant_b, pay = bodies[:4]
    back = bodies[5 if after else 4]
    a, b = pay["actor"], pay["payload"]["to"]
    require(first["kind"] == "transfer" and first["actor"] == "sponsor" and
            first["payload"] == {"amount": 1, "fee": 9, "to": "recipient"}, "bootstrap")
    for grant, who in ((grant_a, a), (grant_b, b)):
        p = grant["payload"]
        require(grant["actor"] == "sponsor" and grant["kind"] == "sponsor_account" and
                (p["account"], p["amount"], p["fee"]) == (who, 100, 14), "grant")
    require(a != b and pay["kind"] == back["kind"] == "transfer" and
            pay["payload"] == {"amount": 7, "fee": 9, "to": b} and back["actor"] == b and
            back["payload"] == {"amount": 3, "fee": 9, "to": a}, "transfers")
    for h, left, right, fees in [(3, (100, 0), (100, 0), 37), (4, (84, 1), (107, 0), 46),
                                  (6 if after else 5, (87, 1), (95, 1), 55)]:
        require(snapshots[h] == {a: left, b: right, "treasury": (fees, 0), "recipient": (1, 0),
                                 "sponsor": (9762, 3)}, "balances or nonces")
    if catchup or after:
        more = bodies[-1]
        require(more["kind"] == "transfer" and more["actor"] == a and
                more["payload"] == {"amount": 2, "fee": 9, "to": b}, "continuation")
        require(snapshots[-1] == {a: (76, 2), b: (97, 1), "treasury": (64, 0), "recipient": (1, 0),
                                 "sponsor": (9762, 3)}, "continued balances or nonces")
        print("PASS", chain.chain_id, "h4", tx, f"h{count-1}", ids[-2], f"h{count}", chain.tip, "A=76 B=97 fees=64 supply=10000")
    else:
        print("PASS", chain.chain_id, "h4", tx, "h5", chain.tip, "A=87 B=95 fees=55 supply=10000")


if __name__ == "__main__":
    crypto.OpenSSLCrypto.generate = crypto.OpenSSLCrypto.sign = StandardCrypto.sign = deny
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("profile_pin")
    parser.add_argument("tx")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--catchup", action="store_true")
    mode.add_argument("--after", help="return payment ID for the seven-block seat replacement")
    args = parser.parse_args()
    require(args.archive.stat().st_size < 2**21, "oversize")
    require(hashlib.sha256(args.archive.read_bytes()).hexdigest() == args.sha256, "archive SHA-256")
    with ZipFile(args.archive) as z:
        names = ["1.json", "4.json", "5.json", "history.jsonl", "profile.json", "receipt.json"]
        if args.after is not None:
            require(len(args.after) == 64, "missing second ID")
            names.remove("receipt.json")
            names.extend(["2.json", "3.json", "6.json", "7.json", "deployment.json", "before.json", "after.json"])
        if args.catchup:
            names.extend(["2.json", "3.json", "6.json", "deployment.json", "simulated-renewal.json"])
        require(sorted(z.namelist()) == sorted(names), "members")
        require(sum(i.file_size for i in z.infolist()) < 2**22, "expanded size")
        verify({k: z.read(k) for k in z.namelist()}, args.profile_pin, args.tx, args.catchup, args.after)
