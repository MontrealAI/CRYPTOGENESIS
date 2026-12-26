"""Check all three offline accounting reports against the declared workload."""
from hashlib import file_digest
import json
from pathlib import Path
import sys


def require(ok, why):
    if not ok:
        raise ValueError(why)


def check(folder):
    # Independent decimal allocation and amount calculation, in native atoms.
    accounts = dict(zip(("frontier-reserve", "network-security", "ecosystem", "treasury", "founder"),
                        (v * 10**9 for v in (500000000, 200000000, 150000000, 97800000, 52200000))))
    actors = list(accounts)[:3]
    prior, first, volume = None, None, 0
    for version, height in enumerate((64, 512, 1280), 1):
        report = json.loads((folder / f"audit-{height}.json").read_bytes())
        pin = report["snapshot"]
        require(report["receipts"] == height == pin["height"], "height")
        require(report["policy_version"] == version == report["retained_records"], "witness sequence")
        require(report["prefix_verified"] == prior, "prior prefix")
        require(report["authorization"] == "NONE" and report["live_qualification"] == "HOLD", "scope")
        identity = pin["chain"], pin["origin"], pin["deferred"], report["first_envelope"]
        if not first:
            first = identity
        require(identity == first, "different chain, initial pin or envelope")
        with (folder / f"{height}.jsonl").open("rb") as stream:
            require(file_digest(stream, "sha256").hexdigest() == report["index_sha256"], "index")
            stream.seek(0)
            for n in range(1, height+1):
                row, tip, _, envelope = json.loads(next(stream))
                require(row == n and ((n == 1280) == (envelope == pin["deferred"])), "envelope order")
                if n == 1:
                    require(envelope == report["first_envelope"], "first receipt")
                if prior and n <= prior[0]:
                    continue
                if n == 1280:
                    sender, receiver, amount = "founder", "ecosystem", 7000000001
                else:
                    sender, receiver = actors[n%3], actors[(n+1)%3]
                    amount = divmod(1000003*n, 1000000007)[1] + 1
                accounts[sender] -= amount + 9
                accounts[receiver] += amount
                accounts["treasury"] += 9
                volume += amount
            require(not stream.read(1) and tip == pin["tip"], "tip or trailing data")
        require(report["matched_deferred_at"] == (None if height < 1280 else 1280), "deferred height")
        require(report["balances"] == accounts and sum(accounts.values()) == report["total_atoms"] == 10**18
                and report["fees"] == 9*height and report["transfer_volume"] == volume, "accounting")
        prior = [height, report["index_sha256"]]
    return {"unique_payments": 1280, "final_atoms": 10**18, "deferred_at": 1280,
            "fee_atoms": 11520, "scope": "offline transfer fixture only", "authorization": "NONE"}


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1])), sort_keys=True))
